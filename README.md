# Samudaya — Community Hall Booking and Management System

A college-project prototype with a public hall discovery website, customer account, booking workflow, admin dashboard and SQLite database.

## 1. Requirements
- Python 3.10 or newer
- VS Code (recommended)
- Internet connection for Google Fonts and sample hall photographs

## 2. Folder structure
```text
community_hall_booking_system/
├── app.py
├── requirements.txt
├── community_hall.db       # created automatically on first run
├── templates/
│   └── index.html
└── static/
    ├── css/style.css
    └── js/app.js
```

## 3. Run the project (Windows)
1. Extract the ZIP file.
2. Open the extracted `community_hall_booking_system` folder in VS Code.
3. Open Terminal → New Terminal.
4. (Recommended) Create a virtual environment:
   ```bash
   python -m venv venv
   ```
5. Activate it:
   ```bash
   venv\\Scripts\\activate
   ```
6. Install Flask:
   ```bash
   pip install -r requirements.txt
   ```
7. Start the application:
   ```bash
   python app.py
   ```
8. Open this address in Chrome:
   `http://127.0.0.1:5000`

Do not double-click `index.html`; Flask serves the page and its API routes.

## 4. Demo logins
**Administrator**
- Email: `admin@samudaya.in`
- Password: `Admin@123`

**Customer**
- Select Register on the website and create your own account.

## 5. Main features included
### Public website
- Responsive home page, navigation, venue search, featured halls, facilities, about, contact and FAQ.
- Hall cards with image, location, capacity, daily price, rating and facilities.
- Search by location, maximum price, minimum capacity and facility.
- Hall details, address, rules and customer reviews.

### Customer features
- Registration and login with password hashing and a persistent, randomly generated local session secret.
- Customer dashboard and profile details.
- Hall/date/time selection and availability check.
- Booking request with guest count and additional requirements.
- Backend overlap validation for the same hall/date/time.
- Booking reference, Pending status and price estimate.
- Simulated advance payment (30% of total), available only after administrator approval, with payment record and transaction reference.
- Booking cancellation before the event date, notifications and printable receipt.
- Feedback/review endpoint (approved booking required).

### Administrator features
- Separate role-based admin login.
- Dashboard totals, monthly booking counts, popular halls and recorded demo revenue.
- Hall creation, editing, pricing/facilities changes and maintenance toggle.
- Remove halls from public listings.
- Approve, reject or cancel booking requests.
- View customers and enable/disable accounts.
- View simulated payment records.
- View and resolve enquiries/complaints.

## 6. Booking price calculation
The prototype uses:
- Hall rental = hall's daily price
- Additional service charges = 10% of hall rental
- Total = rental + service charges
- Advance = 30% of total

These are demonstration rules and can be changed in `app.py`.

## 7. Important notes and limitations
- Payments are simulated. No money is collected and no payment gateway is connected.
- Notifications are stored in the app database; no SMS/email provider is connected.
- Forgot password explains the prototype limitation; it does not send a reset email.
- Kannada language button is a visible demonstration control; full translated content needs translation strings.
- Hall photographs are remote sample images; the hall form accepts an image URL. Local image upload is not implemented.
- The review API is present and requires an approved booking; a customer review-entry screen can be added as an extension.
- Reports show database-derived counts and lists; advanced downloadable charts/CSV exports are not included.
- Sample venue details, ratings, prices and reviews are demonstration data. Verify real-world details before actual use.
- This is a learning prototype, not a production booking/payment system. The app now creates a strong local session secret in the ignored `instance/` folder when `SECRET_KEY` is not set. For deployment, set `SECRET_KEY`, enable HTTPS and set `COOKIE_SECURE=1`; also add CSRF protection, stricter validation/rate limiting, secure admin password management, audit logs, backups and a real payment provider.

## 8. Reset demonstration data
Stop the server, delete `community_hall.db`, then run `python app.py` again. The database and sample halls/admin account are recreated automatically.
