
# 🏥 Hospital Appointment System

Django web app for managing hospital appointments, patient records, and doctor schedules.

## ✨ Features
- User login/register (Patient, Doctor, Admin)
- Book, reschedule, cancel appointments
- Doctor dashboard & patient history
- Email notifications
- Responsive UI

## 🛠️ Tech Stack
- Django 4.2, Python 3.10+
- PostgreSQL / SQLite3
- HTML, Tailwind/Bootstrap, JavaScript

## 🚀 Quick Start
```bash
git clone https://github.com/pallavi-dhadage/Hospital-appointment-system.git
cd hospital_appointment
python -m venv venv
source venv/bin/activate  # or venv\Scripts\activate on Windows
pip install django
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

## 📁 Project Structure
```
hospital_appointment/
├── appointments/          # main app (models, views, templates)
├── templates/             # base.html, home, login, register, patient_history
├── manage.py
└── db.sqlite3
```

## 📄 License
MIT

## 🙋‍♀️ Author
Pallavi Dhadage – [GitHub](https://github.com/pallavi-dhadage)

⭐ Star if useful!

