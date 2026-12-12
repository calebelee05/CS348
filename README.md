# CS348 Lab Equipment Booking

A Django web application for viewing, creating, and managing laboratory equipment
bookings. It also provides a report page with filters and booking statistics.

## Requirements

- Python 3.10 or newer
- Django 5.1 or newer

Django 5.1+ is required for the SQLite `transaction_mode` option configured by
this project.

## Set up the application

Run these commands from the project directory (the directory containing
`manage.py`).

### macOS or Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install "Django>=5.1"
python manage.py migrate
```

### Windows PowerShell

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install "Django>=5.1"
python manage.py migrate
```

The application uses SQLite, stored in `db.sqlite3` in the project directory.
`migrate` creates or updates the database schema.

## Add sample data (optional)

To populate the application with sample labs, researchers, and equipment, run:

```bash
python manage.py shell < seed_data.py
```

The seed script inserts records and is intended to be run once against an empty
database. Skip this step if the database already contains the sample records;
running it again can fail because researcher email addresses must be unique.

## Start the website

From the project directory, with the virtual environment activated, run:

```bash
python manage.py runserver
```

Open these URLs in your browser:

- **Bookings:** <http://127.0.0.1:8000/booking/>
- **Booking report:** <http://127.0.0.1:8000/booking/report/>
- **Hello page:** <http://127.0.0.1:8000/hello/>
- **Django admin:** <http://127.0.0.1:8000/admin/>

The booking page lets you add, edit, and delete bookings. To sign in to the
admin site, create an administrator account first:

```bash
python manage.py createsuperuser
```

Stop the development server with `Ctrl+C`. `runserver` is for local development;
do not use Django's development server or the development settings for
production deployment.
