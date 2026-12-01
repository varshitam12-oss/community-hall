from flask import Flask, render_template, request, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from datetime import datetime, date
import sqlite3, os, uuid, json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "community_hall.db")
app = Flask(__name__)

# Use an environment secret when supplied; otherwise create and persist a
# strong local secret so sessions remain valid across normal restarts.
SECRET_DIR = os.path.join(BASE_DIR, "instance")
SECRET_FILE = os.path.join(SECRET_DIR, "secret_key")
os.makedirs(SECRET_DIR, exist_ok=True)

secret_key = os.environ.get("SECRET_KEY")
if not secret_key:
    if os.path.exists(SECRET_FILE):
        with open(SECRET_FILE, "r", encoding="utf-8") as secret_file:
            secret_key = secret_file.read().strip()
    else:
        secret_key = uuid.uuid4().hex + uuid.uuid4().hex
        with open(SECRET_FILE, "w", encoding="utf-8") as secret_file:
            secret_file.write(secret_key)

app.secret_key = secret_key
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.environ.get("COOKIE_SECURE", "0") == "1",
)

def db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with db() as con:
        con.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
          phone TEXT NOT NULL, password TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'user',
          active INTEGER NOT NULL DEFAULT 1, created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS halls(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, location TEXT NOT NULL,
          address TEXT NOT NULL, capacity INTEGER NOT NULL, price REAL NOT NULL,
          description TEXT NOT NULL, facilities TEXT NOT NULL, rules TEXT NOT NULL,
          image TEXT NOT NULL, rating REAL DEFAULT 4.5, active INTEGER DEFAULT 1,
          maintenance INTEGER DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS bookings(
          id INTEGER PRIMARY KEY AUTOINCREMENT, reference TEXT UNIQUE NOT NULL,
          user_id INTEGER NOT NULL, hall_id INTEGER NOT NULL, event_type TEXT NOT NULL,
          event_date TEXT NOT NULL, start_time TEXT NOT NULL, end_time TEXT NOT NULL,
          guests INTEGER NOT NULL, requirements TEXT DEFAULT '', rental REAL NOT NULL,
          services REAL NOT NULL, total REAL NOT NULL, advance REAL NOT NULL,
          status TEXT NOT NULL DEFAULT 'Pending', payment_status TEXT NOT NULL DEFAULT 'Pending',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(hall_id) REFERENCES halls(id)
        );
        CREATE TABLE IF NOT EXISTS payments(
          id INTEGER PRIMARY KEY AUTOINCREMENT, booking_id INTEGER NOT NULL,
          amount REAL NOT NULL, method TEXT NOT NULL, status TEXT NOT NULL,
          transaction_ref TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(booking_id) REFERENCES bookings(id)
        );
        CREATE TABLE IF NOT EXISTS reviews(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, hall_id INTEGER NOT NULL,
          rating INTEGER NOT NULL, comment TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(user_id) REFERENCES users(id), FOREIGN KEY(hall_id) REFERENCES halls(id)
        );
        CREATE TABLE IF NOT EXISTS enquiries(
          id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL,
          subject TEXT NOT NULL, message TEXT NOT NULL, status TEXT DEFAULT 'Open',
          created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS notifications(
          id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL,
          message TEXT NOT NULL, is_read INTEGER DEFAULT 0, created_at TEXT DEFAULT CURRENT_TIMESTAMP,
          FOREIGN KEY(user_id) REFERENCES users(id)
        );
        """)
        # Indexes speed up common booking, dashboard and notification lookups.
        con.executescript("""
        CREATE INDEX IF NOT EXISTS idx_booking_hall_date_status
          ON bookings(hall_id, event_date, status);
        CREATE INDEX IF NOT EXISTS idx_booking_user
          ON bookings(user_id);
        CREATE INDEX IF NOT EXISTS idx_notifications_user
          ON notifications(user_id);
        """)
        admin = con.execute("SELECT id FROM users WHERE email='admin@samudaya.in'").fetchone()
        if not admin:
            con.execute("INSERT INTO users(name,email,phone,password,role) VALUES(?,?,?,?,?)",
                ("System Administrator","admin@samudaya.in","9999999999",
                 generate_password_hash("Admin@123"),"admin"))
        if con.execute("SELECT COUNT(*) FROM halls").fetchone()[0] == 0:
            samples = [
              ("Green Palace Convention Hall","Jayanagar, Bengaluru","12th Main, Jayanagar 4th Block, Bengaluru, Karnataka",800,45000,
               "A spacious and elegant venue for weddings, receptions and large celebrations.",
               ["Parking","Air conditioning","Catering","Stage","Generator","Decoration"],
               "No smoking. Outside catering requires approval. Keep music within permitted hours.",
               "https://images.unsplash.com/photo-1519167758481-83f550bb49b3?auto=format&fit=crop&w=1200&q=85",4.8),
              ("Sankalpa Community Centre","JP Nagar, Bengaluru","5th Phase, JP Nagar, Bengaluru, Karnataka",350,22000,
               "A comfortable modern hall suited for birthdays, meetings and cultural events.",
               ["Parking","Air conditioning","Projector","Sound system","Kitchen"],
               "Return the venue in clean condition. Damages are chargeable.",
               "https://images.unsplash.com/photo-1511795409834-ef04bbd61622?auto=format&fit=crop&w=1200&q=85",4.6),
              ("Mahalakshmi Kalyana Mantapa","Basavanagudi, Bengaluru","DVG Road, Basavanagudi, Bengaluru, Karnataka",1000,60000,
               "Traditional function hall with a large dining area and ample guest seating.",
               ["Parking","Catering","Dining hall","Stage","Generator","Changing rooms"],
               "Booking is confirmed only after administrator approval and advance payment.",
               "https://images.unsplash.com/photo-1464366400600-7168b8af9bc3?auto=format&fit=crop&w=1200&q=85",4.9),
              ("Namma Ooru Mini Hall","Banashankari, Bengaluru","Banashankari 2nd Stage, Bengaluru, Karnataka",150,12000,
               "An affordable and welcoming space for small family functions and meetings.",
               ["Air conditioning","Projector","Sound system","Kitchen"],
               "Maximum capacity must be followed. Decorations need prior approval.",
               "https://images.unsplash.com/photo-1507504031003-b417219a0?auto=format&fit=crop&w=1200&q=85",4.4),
              ("Unity Cultural Auditorium","Malleshwaram, Bengaluru","Sampige Road, Malleshwaram, Bengaluru, Karnataka",500,32000,
               "Flexible auditorium for cultural programmes, seminars and community gatherings.",
               ["Parking","Stage","Projector","Sound system","Generator","Air conditioning"],
               "Technical equipment must be operated by authorised staff.",
               "https://images.unsplash.com/photo-1506157786151-b8491531f063?auto=format&fit=crop&w=1200&q=85",4.7)
            ]
            for h in samples:
                con.execute("""INSERT INTO halls(name,location,address,capacity,price,description,facilities,rules,image,rating)
                  VALUES(?,?,?,?,?,?,?,?,?,?)""",
                  (h[0],h[1],h[2],h[3],h[4],h[5],json.dumps(h[6]),h[7],h[8],h[9]))

def current_user():
    if not session.get("user_id"): return None
    with db() as con:
        row = con.execute("SELECT id,name,email,phone,role,active FROM users WHERE id=?",
                          (session["user_id"],)).fetchone()
        return dict(row) if row else None

def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or not user["active"]:
            return jsonify(error="Please log in to continue."), 401
        return fn(*args, **kwargs)
    return wrapper

def admin_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if not user or not user["active"] or user["role"] != "admin":
            return jsonify(error="Administrator access required."), 403
        return fn(*args, **kwargs)
    return wrapper

def notify(con, user_id, message):
    con.execute("INSERT INTO notifications(user_id,message) VALUES(?,?)",(user_id,message))

@app.route("/")
def home():
    return render_template("index.html")

@app.get("/api/me")
def me():
    return jsonify(user=current_user())

@app.post("/api/register")
def register():
    data=request.get_json(silent=True) or {}
    name=str(data.get("name","")).strip(); email=str(data.get("email","")).strip().lower()
    phone=str(data.get("phone","")).strip(); password=str(data.get("password",""))
    if len(name)<2 or "@" not in email or len(phone)<10 or len(password)<8:
        return jsonify(error="Enter a valid name, email, phone number and password (at least 8 characters)."),400
    try:
        with db() as con:
            cur=con.execute("INSERT INTO users(name,email,phone,password) VALUES(?,?,?,?)",
                (name,email,phone,generate_password_hash(password)))
            uid=cur.lastrowid
        session["user_id"]=uid
        return jsonify(message="Account created successfully.",user=current_user()),201
    except sqlite3.IntegrityError:
        return jsonify(error="An account with this email already exists."),409

@app.post("/api/login")
def login():
    data=request.get_json(silent=True) or {}
    email=str(data.get("email","")).strip().lower(); password=str(data.get("password",""))
    with db() as con:
        user=con.execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
    if not user or not check_password_hash(user["password"],password) or not user["active"]:
        return jsonify(error="Invalid email/password or inactive account."),401
    session["user_id"]=user["id"]
    return jsonify(message="Login successful.",user=current_user())

@app.post("/api/logout")
def logout():
    session.clear()
    return jsonify(message="Logged out.")

@app.get("/api/halls")
def halls():
    location=request.args.get("location","").lower()
    max_price=request.args.get("max_price",type=float)
    min_capacity=request.args.get("capacity",type=int)
    facility=request.args.get("facility","").lower()
    with db() as con:
        rows=con.execute("SELECT * FROM halls WHERE active=1 AND maintenance=0 ORDER BY id DESC").fetchall()
    result=[]
    for r in rows:
        item=dict(r); item["facilities"]=json.loads(item["facilities"])
        if location and location not in (item["location"]+" "+item["address"]).lower(): continue
        if max_price is not None and item["price"]>max_price: continue
        if min_capacity is not None and item["capacity"]<min_capacity: continue
        if facility and facility not in [x.lower() for x in item["facilities"]]: continue
        result.append(item)
    return jsonify(halls=result)

@app.get("/api/halls/<int:hall_id>")
def hall_detail(hall_id):
    with db() as con:
        h=con.execute("SELECT * FROM halls WHERE id=? AND active=1",(hall_id,)).fetchone()
        if not h: return jsonify(error="Hall not found."),404
        reviews=con.execute("""SELECT r.rating,r.comment,r.created_at,u.name FROM reviews r
          JOIN users u ON u.id=r.user_id WHERE r.hall_id=? ORDER BY r.id DESC""",(hall_id,)).fetchall()
    item=dict(h); item["facilities"]=json.loads(item["facilities"]); item["reviews"]=[dict(x) for x in reviews]
    return jsonify(hall=item)

@app.get("/api/availability")
def availability():
    hall_id=request.args.get("hall_id",type=int); day=request.args.get("date","")
    if not hall_id or not day: return jsonify(error="Hall and date are required."),400
    try: datetime.strptime(day,"%Y-%m-%d")
    except ValueError: return jsonify(error="Invalid date."),400
    with db() as con:
        rows=con.execute("""SELECT start_time,end_time FROM bookings WHERE hall_id=? AND event_date=?
          AND status IN ('Pending','Approved')""",(hall_id,day)).fetchall()
    return jsonify(booked=[dict(x) for x in rows],slots=[
      {"start":"09:00","end":"13:00","label":"Morning (9 AM – 1 PM)"},
      {"start":"14:00","end":"18:00","label":"Afternoon (2 PM – 6 PM)"},
      {"start":"19:00","end":"23:00","label":"Evening (7 PM – 11 PM)"}])

@app.post("/api/bookings")
@login_required
def create_booking():
    d=request.get_json(silent=True) or {}
    required=["hall_id","event_type","event_date","start_time","end_time","guests"]
    if any(d.get(k) in (None,"") for k in required): return jsonify(error="Complete all required booking fields."),400
    try:
        hall_id=int(d["hall_id"]); guests=int(d["guests"])
        event_day=datetime.strptime(d["event_date"],"%Y-%m-%d").date()
        start=datetime.strptime(d["start_time"],"%H:%M").time()
        end=datetime.strptime(d["end_time"],"%H:%M").time()
    except (ValueError,TypeError): return jsonify(error="Check the date, time, guest count and hall."),400
    if event_day < date.today(): return jsonify(error="You cannot book a date in the past."),400
    if end<=start or guests<1: return jsonify(error="End time must be after start time and guests must be positive."),400
    with db() as con:
        con.execute("BEGIN IMMEDIATE")
        hall=con.execute("SELECT * FROM halls WHERE id=? AND active=1 AND maintenance=0",(hall_id,)).fetchone()
        if not hall: return jsonify(error="This hall is unavailable."),400
        if guests>hall["capacity"]: return jsonify(error=f"Guest count exceeds hall capacity ({hall['capacity']})."),400
        conflict=con.execute("""SELECT id FROM bookings WHERE hall_id=? AND event_date=?
          AND status IN ('Pending','Approved') AND start_time < ? AND end_time > ?""",
          (hall_id,d["event_date"],end.strftime("%H:%M"),start.strftime("%H:%M"))).fetchone()
        if conflict: return jsonify(error="This time overlaps an existing booking. Please choose another slot."),409
        rental=float(hall["price"]); services=round(rental*0.10,2); total=rental+services; advance=round(total*0.30,2)
        ref="SHB-"+uuid.uuid4().hex[:8].upper()
        cur=con.execute("""INSERT INTO bookings(reference,user_id,hall_id,event_type,event_date,start_time,end_time,
          guests,requirements,rental,services,total,advance) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)""",
          (ref,session["user_id"],hall_id,str(d["event_type"]),d["event_date"],start.strftime("%H:%M"),
           end.strftime("%H:%M"),guests,str(d.get("requirements","")).strip(),rental,services,total,advance))
        bid=cur.lastrowid
        notify(con,session["user_id"],f"Your booking request {ref} has been submitted and is Pending approval.")
    return jsonify(message="Booking request submitted.",reference=ref,booking_id=bid,
      price={"rental":rental,"services":services,"total":total,"advance":advance}),201

@app.get("/api/my-bookings")
@login_required
def my_bookings():
    with db() as con:
        rows=con.execute("""SELECT b.*,h.name hall_name,h.location FROM bookings b JOIN halls h ON h.id=b.hall_id
          WHERE b.user_id=? ORDER BY b.created_at DESC""",(session["user_id"],)).fetchall()
    return jsonify(bookings=[dict(x) for x in rows])

@app.post("/api/bookings/<int:booking_id>/cancel")
@login_required
def cancel_booking(booking_id):
    with db() as con:
        b=con.execute("SELECT * FROM bookings WHERE id=? AND user_id=?",(booking_id,session["user_id"])).fetchone()
        if not b: return jsonify(error="Booking not found."),404
        if b["status"] not in ("Pending","Approved"): return jsonify(error="This booking cannot be cancelled."),400
        if b["event_date"] <= date.today().isoformat(): return jsonify(error="Bookings on or before today cannot be cancelled online."),400
        con.execute("UPDATE bookings SET status='Cancelled' WHERE id=?",(booking_id,))
        notify(con,b["user_id"],f"Booking {b['reference']} was cancelled.")
    return jsonify(message="Booking cancelled.")

@app.post("/api/payments")
@login_required
def pay():
    d=request.get_json(silent=True) or {}
    bid=d.get("booking_id"); method=str(d.get("method","Demo payment"))
    with db() as con:
        b=con.execute("SELECT * FROM bookings WHERE id=? AND user_id=?",(bid,session["user_id"])).fetchone()
        if not b: return jsonify(error="Booking not found."),404
        if b["status"] != "Approved":
            return jsonify(error="Payment is available only after booking approval."), 400
        if b["payment_status"]=="Paid": return jsonify(error="Advance already paid."),409
        tx="DEMO-"+uuid.uuid4().hex[:10].upper()
        con.execute("INSERT INTO payments(booking_id,amount,method,status,transaction_ref) VALUES(?,?,?,?,?)",
                    (bid,b["advance"],method,"Paid",tx))
        con.execute("UPDATE bookings SET payment_status='Paid' WHERE id=?",(bid,))
        notify(con,b["user_id"],f"Demo advance payment received for {b['reference']}.")
    return jsonify(message="Demo payment successful.",transaction_ref=tx,amount=b["advance"])

@app.post("/api/reviews")
@login_required
def review():
    d=request.get_json(silent=True) or {}
    try: hid=int(d.get("hall_id")); rating=int(d.get("rating")); comment=str(d.get("comment","")).strip()
    except (ValueError,TypeError): return jsonify(error="Invalid review."),400
    if rating<1 or rating>5 or len(comment)<3: return jsonify(error="Choose a 1–5 rating and enter a comment."),400
    with db() as con:
        exists=con.execute("SELECT id FROM bookings WHERE user_id=? AND hall_id=? AND status='Approved'",
                           (session["user_id"],hid)).fetchone()
        if not exists: return jsonify(error="Only customers with an approved booking can review this hall."),403
        con.execute("INSERT INTO reviews(user_id,hall_id,rating,comment) VALUES(?,?,?,?)",
                    (session["user_id"],hid,rating,comment))
        con.execute("UPDATE halls SET rating=(SELECT ROUND(AVG(rating),1) FROM reviews WHERE hall_id=?) WHERE id=?",
                    (hid,hid))
    return jsonify(message="Thank you for your feedback.")

@app.post("/api/enquiries")
def enquiry():
    d=request.get_json(silent=True) or {}
    vals=[str(d.get(k,"")).strip() for k in ("name","email","subject","message")]
    if any(not x for x in vals) or "@" not in vals[1]: return jsonify(error="Complete all contact form fields with a valid email."),400
    with db() as con: con.execute("INSERT INTO enquiries(name,email,subject,message) VALUES(?,?,?,?)",vals)
    return jsonify(message="Your enquiry has been received. Our team will contact you.")

@app.get("/api/notifications")
@login_required
def notifications():
    with db() as con:
        rows=con.execute("SELECT * FROM notifications WHERE user_id=? ORDER BY id DESC LIMIT 30",
                         (session["user_id"],)).fetchall()
        con.execute("UPDATE notifications SET is_read=1 WHERE user_id=?",(session["user_id"],))
    return jsonify(notifications=[dict(x) for x in rows])

@app.get("/api/admin/stats")
@admin_required
def admin_stats():
    with db() as con:
        stats={
          "halls":con.execute("SELECT COUNT(*) FROM halls").fetchone()[0],
          "users":con.execute("SELECT COUNT(*) FROM users WHERE role='user'").fetchone()[0],
          "bookings":con.execute("SELECT COUNT(*) FROM bookings").fetchone()[0],
          "pending":con.execute("SELECT COUNT(*) FROM bookings WHERE status='Pending'").fetchone()[0],
          "approved":con.execute("SELECT COUNT(*) FROM bookings WHERE status='Approved'").fetchone()[0],
          "cancelled":con.execute("SELECT COUNT(*) FROM bookings WHERE status='Cancelled'").fetchone()[0],
          "revenue":con.execute("SELECT COALESCE(SUM(amount),0) FROM payments WHERE status='Paid'").fetchone()[0]
        }
        monthly=con.execute("""SELECT substr(event_date,1,7) month,COUNT(*) bookings FROM bookings
          GROUP BY substr(event_date,1,7) ORDER BY month DESC LIMIT 6""").fetchall()
        popular=con.execute("""SELECT h.name,COUNT(b.id) bookings FROM halls h LEFT JOIN bookings b ON h.id=b.hall_id
          GROUP BY h.id ORDER BY bookings DESC LIMIT 5""").fetchall()
    return jsonify(stats=stats,monthly=[dict(x) for x in monthly],popular=[dict(x) for x in popular])

@app.get("/api/admin/bookings")
@admin_required
def admin_bookings():
    with db() as con:
        rows=con.execute("""SELECT b.*,u.name customer,u.email,u.phone,h.name hall_name FROM bookings b
          JOIN users u ON u.id=b.user_id JOIN halls h ON h.id=b.hall_id ORDER BY b.created_at DESC""").fetchall()
    return jsonify(bookings=[dict(x) for x in rows])

@app.put("/api/admin/bookings/<int:bid>")
@admin_required
def update_booking(bid):
    d=request.get_json(silent=True) or {}; status=d.get("status")
    if status not in ("Approved","Rejected","Cancelled"): return jsonify(error="Invalid booking status."),400
    with db() as con:
        b=con.execute("SELECT * FROM bookings WHERE id=?",(bid,)).fetchone()
        if not b: return jsonify(error="Booking not found."),404
        if status=="Approved":
            clash=con.execute("""SELECT id FROM bookings WHERE hall_id=? AND event_date=? AND id<>?
              AND status='Approved' AND start_time < ? AND end_time > ?""",
              (b["hall_id"],b["event_date"],bid,b["end_time"],b["start_time"])).fetchone()
            if clash: return jsonify(error="Cannot approve: another approved booking overlaps this time."),409
        con.execute("UPDATE bookings SET status=? WHERE id=?",(status,bid))
        notify(con,b["user_id"],f"Your booking {b['reference']} status is now {status}.")
    return jsonify(message=f"Booking {status.lower()}.")

@app.get("/api/admin/users")
@admin_required
def admin_users():
    with db() as con:
        rows=con.execute("""SELECT u.id,u.name,u.email,u.phone,u.active,u.created_at,
          COUNT(b.id) booking_count FROM users u LEFT JOIN bookings b ON b.user_id=u.id
          WHERE u.role='user' GROUP BY u.id ORDER BY u.id DESC""").fetchall()
    return jsonify(users=[dict(x) for x in rows])

@app.put("/api/admin/users/<int:uid>")
@admin_required
def toggle_user(uid):
    with db() as con:
        row=con.execute("SELECT active FROM users WHERE id=? AND role='user'",(uid,)).fetchone()
        if not row: return jsonify(error="User not found."),404
        con.execute("UPDATE users SET active=? WHERE id=?",(0 if row["active"] else 1,uid))
    return jsonify(message="User account updated.")

@app.route("/api/admin/halls",methods=["GET","POST"])
@admin_required
def admin_halls():
    if request.method=="GET":
        with db() as con: rows=con.execute("SELECT * FROM halls ORDER BY id DESC").fetchall()
        result=[]
        for r in rows:
            x=dict(r); x["facilities"]=json.loads(x["facilities"]); result.append(x)
        return jsonify(halls=result)
    d=request.get_json(silent=True) or {}
    try:
        vals=(str(d["name"]).strip(),str(d["location"]).strip(),str(d["address"]).strip(),
          int(d["capacity"]),float(d["price"]),str(d["description"]).strip(),
          json.dumps(d.get("facilities",[])),str(d.get("rules","")).strip(),
          str(d.get("image","")).strip() or "https://images.unsplash.com/photo-1519167758481-83f550bb49b3?auto=format&fit=crop&w=1200&q=85")
        if not all([vals[0],vals[1],vals[2]]) or vals[3]<1 or vals[4]<=0: raise ValueError()
    except (KeyError,ValueError,TypeError): return jsonify(error="Enter valid hall details."),400
    with db() as con:
        con.execute("""INSERT INTO halls(name,location,address,capacity,price,description,facilities,rules,image)
          VALUES(?,?,?,?,?,?,?,?,?)""",vals)
    return jsonify(message="Hall added."),201

@app.put("/api/admin/halls/<int:hid>")
@admin_required
def edit_hall(hid):
    d=request.get_json(silent=True) or {}
    try:
        vals=(str(d["name"]).strip(),str(d["location"]).strip(),str(d["address"]).strip(),int(d["capacity"]),
          float(d["price"]),str(d["description"]).strip(),json.dumps(d.get("facilities",[])),
          str(d.get("rules","")).strip(),str(d.get("image","")).strip(),int(bool(d.get("maintenance",False))),hid)
    except (KeyError,ValueError,TypeError): return jsonify(error="Invalid hall details."),400
    with db() as con:
        cur=con.execute("""UPDATE halls SET name=?,location=?,address=?,capacity=?,price=?,description=?,
          facilities=?,rules=?,image=?,maintenance=? WHERE id=?""",vals)
        if not cur.rowcount: return jsonify(error="Hall not found."),404
    return jsonify(message="Hall updated.")

@app.delete("/api/admin/halls/<int:hid>")
@admin_required
def delete_hall(hid):
    with db() as con:
        has=con.execute("SELECT id FROM bookings WHERE hall_id=? LIMIT 1",(hid,)).fetchone()
        if has: con.execute("UPDATE halls SET active=0 WHERE id=?",(hid,))
        else: con.execute("DELETE FROM halls WHERE id=?",(hid,))
    return jsonify(message="Hall removed from public listings.")

@app.get("/api/admin/payments")
@admin_required
def admin_payments():
    with db() as con:
        rows=con.execute("""SELECT p.*,b.reference,u.name customer,h.name hall_name FROM payments p
          JOIN bookings b ON b.id=p.booking_id JOIN users u ON u.id=b.user_id
          JOIN halls h ON h.id=b.hall_id ORDER BY p.id DESC""").fetchall()
    return jsonify(payments=[dict(x) for x in rows])

@app.get("/api/admin/enquiries")
@admin_required
def admin_enquiries():
    with db() as con: rows=con.execute("SELECT * FROM enquiries ORDER BY id DESC").fetchall()
    return jsonify(enquiries=[dict(x) for x in rows])

@app.put("/api/admin/enquiries/<int:eid>")
@admin_required
def resolve_enquiry(eid):
    with db() as con:
        con.execute("UPDATE enquiries SET status='Resolved' WHERE id=?",(eid,))
    return jsonify(message="Enquiry marked as resolved.")

@app.get("/api/faq")
def faq():
    return jsonify(faq=[
      {"q":"When is my booking confirmed?","a":"Your request first appears as Pending. The administrator reviews it and changes it to Approved or Rejected."},
      {"q":"Can I book a hall that is already reserved?","a":"No. The system checks the selected date and time and prevents overlapping requests."},
      {"q":"How much advance payment is required?","a":"The prototype calculates an advance of 30% of the displayed total. Payment is simulated."},
      {"q":"Can I cancel a booking?","a":"You can request cancellation from your dashboard before the event date, while the booking is Pending or Approved."},
      {"q":"Are the hall photographs and prices real?","a":"This project uses demonstration data. Confirm actual details with the hall manager before making real-world arrangements."}
    ])

if __name__ == "__main__":
    init_db()
    app.run(debug=False, port=5000)
