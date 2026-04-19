# Design Document: Hospital Appointment System

## Overview

The Hospital Appointment System is a Django 5.x web application that allows patients to register, discover doctors, book and cancel appointments, and receive automated email reminders. Administrators manage doctor profiles, availability schedules, and all records through a customised Django admin panel. The frontend uses Bootstrap 5.3 with a dark/light theme toggle.

The existing codebase provides a working skeleton with models, basic views, and a management command for reminders. This design describes the complete, production-quality implementation that fulfils all 14 requirements.

### Key Design Decisions

- **Single Django app (`appointments`)**: All domain logic lives in one app to keep the project simple and avoid over-engineering for a single-domain system.
- **Django's built-in auth**: Registration and login use Django's `User` model extended with `Patient`/`Doctor` one-to-one profiles, avoiding third-party auth libraries.
- **Availability computed at request time**: Open time slots are derived on-the-fly from `DoctorAvailability` records and existing non-cancelled `Appointment` records, rather than pre-materialised into a separate table. This keeps the data model simple and avoids stale slot records.
- **django-crontab for scheduling**: The reminder service is scheduled via `django-crontab` rather than Celery, keeping the deployment footprint small.
- **Client-side theme toggle**: The dark/light theme is managed entirely in JavaScript with `localStorage` persistence, requiring no server-side session changes.

---

## Architecture

The system follows Django's standard MVT (Model-View-Template) architecture with a thin service layer for the availability computation.

```mermaid
graph TD
    Browser["Browser (Bootstrap 5.3)"]
    Nginx["Nginx (reverse proxy)"]
    Gunicorn["Gunicorn (WSGI)"]
    Django["Django 5.x Application"]
    Auth["Auth_System\n(django.contrib.auth)"]
    BookingEngine["Booking_Engine\n(views + forms)"]
    AvailEngine["Availability_Engine\n(slot computation)"]
    ReminderSvc["Reminder_Service\n(management command)"]
    AdminPanel["Admin_Panel\n(customised ModelAdmin)"]
    ORM["Django ORM"]
    SQLite["SQLite (dev)"]
    Postgres["PostgreSQL (prod)"]
    Cron["django-crontab"]
    Email["Email Backend\n(SMTP / console)"]

    Browser -->|HTTPS| Nginx
    Nginx --> Gunicorn
    Gunicorn --> Django
    Django --> Auth
    Django --> BookingEngine
    Django --> AvailEngine
    Django --> AdminPanel
    BookingEngine --> ORM
    AvailEngine --> ORM
    AdminPanel --> ORM
    Auth --> ORM
    ORM --> SQLite
    ORM --> Postgres
    Cron -->|"*/1 * * * *"| ReminderSvc
    ReminderSvc --> ORM
    ReminderSvc --> Email
```

### Request Flow

1. Browser sends HTTPS request → Nginx → Gunicorn → Django URL router.
2. Django middleware stack runs (Security, Session, CSRF, Auth, Messages, XFrameOptions).
3. URL router dispatches to the appropriate view function.
4. View interacts with models via ORM; for availability pages, the `Availability_Engine` helper computes open slots.
5. View renders a template with Bootstrap 5.3 components and returns an HTTP response.
6. Separately, `django-crontab` fires `send_reminders` once per minute; the command queries tomorrow's confirmed appointments and dispatches emails.

---

## Components and Interfaces

### Auth_System

Handles registration, login, logout, and login-required redirects.

**New URLs:**
| Name | Path | View |
|---|---|---|
| `register` | `/register/` | `register_view` |
| `login` | `/login/` | `login_view` (or `django.contrib.auth.views.LoginView`) |
| `logout` | `/logout/` | `logout_view` |

**`register_view`**:
- Renders a `RegistrationForm` (custom `ModelForm` combining `User` fields + `Patient` fields).
- On valid POST: creates `User` + `Patient` in an atomic transaction, logs the user in, redirects to `doctor_list`.
- On invalid POST: re-renders form with field-level errors.

**`RegistrationForm`** fields: `username`, `first_name`, `last_name`, `email`, `password1`, `password2`, `date_of_birth`, `phone`.

**`LOGIN_URL`** in settings: `/login/` — Django's `@login_required` decorator uses this for redirects with `?next=`.

---

### Booking_Engine

Handles appointment creation with full validation.

**`book_appointment` view** (enhanced):
- Requires authentication (`@login_required`).
- Accepts optional `?doctor=<id>` query parameter to pre-populate the doctor field.
- On valid POST: validates date not in past, validates time slot within a `DoctorAvailability` window, checks for duplicate slot, creates `Appointment` with `status='confirmed'`, redirects to `patient_history` with success message.
- On invalid POST: re-renders form with all entered values and field-level errors.

**`AppointmentForm`** (enhanced `clean` method):
1. Reject `appointment_date` in the past.
2. Verify the `(doctor, appointment_date, appointment_time)` combination is not already occupied by a non-cancelled appointment.
3. Verify the `appointment_time` falls within a `DoctorAvailability` slot for the corresponding weekday.

---

### Availability_Engine

A pure Python helper function (not a class) that computes open time slots.

```python
def get_available_slots(doctor: Doctor, days_ahead: int = 30) -> dict[date, list[time]]:
    """
    Returns a dict mapping each date in the next `days_ahead` days to a list
    of available time slots (times not occupied by a non-cancelled Appointment).
    """
```

**Algorithm:**
1. Fetch all `DoctorAvailability` records for the doctor.
2. For each of the next `days_ahead` calendar days:
   a. Find availability records matching `day_of_week`.
   b. Expand each record into individual `time` slots using `slot_duration_minutes`.
   c. Fetch all non-cancelled `Appointment` records for that doctor on that date.
   d. Subtract booked times from the expanded slot list.
3. Return only dates that have at least one open slot.

---

### Reminder_Service

The existing `send_reminders` management command is enhanced to:
- Wrap `send_mail` in a `try/except` to catch invalid/empty email addresses, log the error, and continue.
- Write a summary line to `/tmp/reminders.log` after processing all appointments.

**`cron.py`** calls `call_command('send_reminders')` and is registered in `CRONJOBS` with `*/1 * * * *`.

---

### Admin_Panel

All four models are registered with custom `ModelAdmin` classes (already in place; minor enhancements needed):

| Model | `list_display` | `search_fields` | `list_filter` |
|---|---|---|---|
| `Doctor` | full name, specialisation, phone | first name, last name, specialisation | — |
| `Patient` | full name, DOB, phone | first name, last name | — |
| `Appointment` | doctor, patient, date, time, status | patient first name, doctor first name | status, doctor, date |
| `DoctorAvailability` | doctor, day, start, end | — | doctor, day of week |

---

### Theme_Manager

A small JavaScript module embedded in `base.html`:

```javascript
// On page load: apply stored theme before render
const theme = localStorage.getItem('theme') || 'light';
document.documentElement.setAttribute('data-bs-theme', theme);
updateToggleIcon(theme);

// Toggle handler
function toggleTheme() {
    const current = document.documentElement.getAttribute('data-bs-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-bs-theme', next);
    localStorage.setItem('theme', next);
    updateToggleIcon(next);
}

function updateToggleIcon(theme) {
    const icon = document.getElementById('theme-icon');
    icon.className = theme === 'dark' ? 'bi bi-sun' : 'bi bi-moon';
}
```

The toggle button in the navbar calls `toggleTheme()` on click.

---

### Frontend (Bootstrap 5.3)

**`base.html`** is fully replaced with:
- `<html data-bs-theme="light">` (overridden by Theme_Manager JS before first render).
- Bootstrap 5.3 CDN links (CSS + JS bundle).
- Bootstrap Icons CDN link.
- Collapsible navbar with hamburger toggle at `<992px`.
- Django messages rendered as dismissible Bootstrap alerts.
- Theme toggle button with moon/sun icon.

**Page-specific templates:**
| Template | Bootstrap components used |
|---|---|
| `doctor_list.html` | Card grid (col-12/col-md-6/col-lg-4), Bootstrap Icons avatar |
| `book_appointment.html` | Form with Bootstrap form controls and validation feedback |
| `cancel_appointment.html` | Confirmation card with danger button |
| `patient_history.html` | `table-responsive` wrapper, colour-coded rows (`table-danger`, `table-success`) |
| `doctor_availability.html` | Grouped slot list by date, "no availability" alert |
| `home.html` (new) | Bootstrap carousel with 3 slides |
| `register.html` (new) | Registration form with Bootstrap controls |
| `login.html` (new) | Login form with Bootstrap controls |

---

## Data Models

The existing models are largely correct. The following additions and corrections are required.

### `Doctor`

```python
class Doctor(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='doctor_profile')
    specialization = models.CharField(max_length=100)
    phone = models.CharField(max_length=20, validators=[phone_validator])
    email = models.EmailField()

    class Meta:
        ordering = ['user__last_name', 'user__first_name']
```

- Add `phone_validator` (regex: `^[0-9 \-\+]{7,15}$`).
- Add `Meta.ordering` for alphabetical doctor list (Req 2.6).

### `Patient`

```python
class Patient(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name='patient_profile')
    date_of_birth = models.DateField()
    phone = models.CharField(max_length=20, validators=[phone_validator])
    address = models.TextField(blank=True)
```

- Add `phone_validator` (same regex as `Doctor`).

### `Appointment`

```python
class Appointment(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('confirmed', 'Confirmed'),
        ('cancelled', 'Cancelled'),
        ('completed', 'Completed'),
    ]
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='appointments')
    patient = models.ForeignKey(Patient, on_delete=models.CASCADE, related_name='appointments')
    appointment_date = models.DateField()
    appointment_time = models.TimeField()
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('doctor', 'appointment_date', 'appointment_time')
        ordering = ['-appointment_date', '-appointment_time']

    def is_available(self) -> bool:
        """Returns True if the appointment is not cancelled and not in the past."""
        if self.status == 'cancelled':
            return False
        today = date.today()
        if self.appointment_date < today:
            return False
        if self.appointment_date == today:
            from datetime import datetime
            return self.appointment_time >= datetime.now().time()
        return True

    def to_dict(self) -> dict:
        """Serialise appointment fields to a plain dictionary."""
        return {
            'doctor_id': self.doctor_id,
            'patient_id': self.patient_id,
            'appointment_date': self.appointment_date.isoformat(),
            'appointment_time': self.appointment_time.isoformat(),
            'reason': self.reason,
            'status': self.status,
        }
```

- Fix `Meta.ordering` to `['-appointment_date', '-appointment_time']` (Req 6.1).
- Add `to_dict()` method to support round-trip serialisation testing (Req 14.6).

### `DoctorAvailability`

```python
class DoctorAvailability(models.Model):
    WEEKDAYS = [
        (0, 'Monday'), (1, 'Tuesday'), (2, 'Wednesday'),
        (3, 'Thursday'), (4, 'Friday'), (5, 'Saturday'), (6, 'Sunday'),
    ]
    doctor = models.ForeignKey(Doctor, on_delete=models.CASCADE, related_name='availabilities')
    day_of_week = models.IntegerField(choices=WEEKDAYS)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_duration_minutes = models.PositiveIntegerField(default=30)

    def clean(self):
        if self.end_time and self.start_time and self.end_time <= self.start_time:
            raise ValidationError({'end_time': 'End time must be after start time.'})
```

- Add `clean()` for model-level validation (Req 3.2, 13.4).
- Change `slot_duration_minutes` to `PositiveIntegerField`.

### Phone Validator (shared)

```python
import re
from django.core.exceptions import ValidationError

def phone_validator(value):
    if not re.match(r'^[0-9 \-\+]{7,15}$', value):
        raise ValidationError(
            'Phone number must be 7–15 characters and contain only digits, spaces, hyphens, and plus signs.'
        )
```

### Entity-Relationship Diagram

```mermaid
erDiagram
    User ||--o| Doctor : "doctor_profile"
    User ||--o| Patient : "patient_profile"
    Doctor ||--o{ DoctorAvailability : "availabilities"
    Doctor ||--o{ Appointment : "appointments"
    Patient ||--o{ Appointment : "appointments"

    User {
        int id PK
        string username
        string first_name
        string last_name
        string email
        string password
    }
    Doctor {
        int id PK
        int user_id FK
        string specialization
        string phone
        string email
    }
    Patient {
        int id PK
        int user_id FK
        date date_of_birth
        string phone
        string address
    }
    Appointment {
        int id PK
        int doctor_id FK
        int patient_id FK
        date appointment_date
        time appointment_time
        string reason
        string status
        datetime created_at
        datetime updated_at
    }
    DoctorAvailability {
        int id PK
        int doctor_id FK
        int day_of_week
        time start_time
        time end_time
        int slot_duration_minutes
    }
```

---

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Appointment serialisation round-trip

*For any* valid `Appointment` object, calling `to_dict()` and then reconstructing an equivalent object from the resulting dictionary SHALL produce a record with identical field values for `doctor_id`, `patient_id`, `appointment_date`, `appointment_time`, `reason`, and `status`.

**Validates: Requirements 14.6**

---

### Property 2: Booked slots are excluded from available slots

*For any* doctor and any date, if a non-cancelled `Appointment` exists for that doctor at a given time, then `get_available_slots()` SHALL NOT include that time in the returned slot list for that date.

**Validates: Requirements 3.3, 14.2**

---

### Property 3: Cancelled slots are re-exposed as available

*For any* doctor and any date, if an `Appointment` exists with `status='cancelled'`, then `get_available_slots()` SHALL include the corresponding time slot in the returned list (assuming it falls within a `DoctorAvailability` window).

**Validates: Requirements 5.5, 3.3**

---

### Property 4: Duplicate booking is always rejected

*For any* doctor, date, and time for which a non-cancelled `Appointment` already exists, submitting the booking form with the same `(doctor, appointment_date, appointment_time)` SHALL be rejected with a validation error and SHALL NOT create a second `Appointment` record.

**Validates: Requirements 4.3, 4.5, 13.1**

---

### Property 5: Past-date booking is always rejected

*For any* `appointment_date` that is strictly before today's date, the `AppointmentForm` SHALL reject the submission and SHALL NOT create an `Appointment` record.

**Validates: Requirements 4.4, 13.2**

---

### Property 6: Reminder emails sent for exactly tomorrow's confirmed appointments

*For any* set of `Appointment` records, the `send_reminders` command SHALL send exactly one email per appointment whose `appointment_date` equals tomorrow and whose `status` is `'confirmed'`, and SHALL send zero emails for all other appointments.

**Validates: Requirements 7.1, 7.2, 14.5**

---

### Property 7: `is_available` correctly reflects appointment state

*For any* `Appointment` object, `is_available()` SHALL return `False` if and only if the appointment's `status` is `'cancelled'` OR its `appointment_date` is strictly before today (or is today with a time already passed), and SHALL return `True` otherwise.

**Validates: Requirements 14.1**

---

### Property 8: Theme toggle is idempotent round-trip

*For any* initial theme value stored in `localStorage`, toggling the theme twice SHALL restore the original theme value in both `localStorage` and the `data-bs-theme` attribute on `<html>`.

**Validates: Requirements 9.2, 9.3**

---

### Property 9: Whitespace-only phone numbers are rejected

*For any* string that does not match the pattern `^[0-9 \-\+]{7,15}$` (including strings shorter than 7 characters, longer than 15, or containing invalid characters), the `phone_validator` SHALL raise a `ValidationError`.

**Validates: Requirements 13.5**

---

## Error Handling

### Form Validation Errors
- All form validation errors are surfaced as field-level messages adjacent to the offending field using Django's form rendering with Bootstrap `is-invalid` classes.
- The form is re-rendered with all previously entered values preserved (Django's default behaviour when `form.is_valid()` returns `False`).

### Duplicate Booking (Race Condition)
- The `unique_together` constraint on `(doctor, appointment_date, appointment_time)` at the database level is the final safeguard. If two concurrent requests pass form validation simultaneously, the second `save()` will raise `IntegrityError`, which the view catches and converts to a user-facing error message.

### Unauthorised Cancellation
- `get_object_or_404(Appointment, id=appointment_id, patient__user=request.user)` ensures that a patient can only cancel their own appointments; any other attempt returns HTTP 404.

### Past-Date Cancellation
- The `cancel_appointment` view checks `appointment.appointment_date < date.today()` before processing; if true, it displays an error message and does not update the record.

### Reminder Service Errors
- Each `send_mail` call is wrapped in `try/except Exception as e`; errors are logged to stderr (and to `/tmp/reminders.log`) and processing continues for remaining appointments.
- Empty or missing email addresses are caught before calling `send_mail`.

### 403 CSRF Errors
- Django's `CsrfViewMiddleware` automatically returns HTTP 403 for state-changing requests with absent or invalid CSRF tokens. No custom handling is required.

### Production Configuration Errors
- `DEBUG=False` with an unconfigured `ALLOWED_HOSTS` causes Django to return HTTP 400 for all requests, preventing accidental exposure of debug information.

---

## Testing Strategy

### Overview

The test suite uses Django's built-in `TestCase` (which wraps each test in a transaction and provides a test client) combined with `hypothesis` for property-based tests. Both unit and integration tests live in `appointments/tests.py`.

### Unit Tests

| Test | What it verifies |
|---|---|
| `test_is_available_past_date` | `is_available()` returns `False` for a past date |
| `test_is_available_cancelled` | `is_available()` returns `False` for a cancelled appointment |
| `test_is_available_future_confirmed` | `is_available()` returns `True` for a future confirmed appointment |
| `test_slot_computation_excludes_booked` | `get_available_slots()` excludes times with non-cancelled appointments |
| `test_slot_computation_includes_cancelled` | `get_available_slots()` includes times with cancelled appointments |
| `test_phone_validator_valid` | Valid phone strings pass `phone_validator` |
| `test_phone_validator_invalid` | Invalid phone strings raise `ValidationError` |
| `test_availability_end_before_start` | `DoctorAvailability.clean()` raises `ValidationError` when `end_time <= start_time` |

### Integration Tests

| Test | What it verifies |
|---|---|
| `test_booking_success` | POST to `/book/` with valid data creates an `Appointment` and redirects |
| `test_booking_duplicate_slot` | POST to `/book/` with a taken slot returns form error "This time slot is already booked." |
| `test_booking_past_date` | POST to `/book/` with a past date returns form error |
| `test_cancellation_success` | POST to `/cancel/<id>/` by the owning patient sets status to `cancelled` |
| `test_cancellation_unauthorised` | POST to `/cancel/<id>/` by a different patient returns HTTP 404 |
| `test_reminder_sends_one_email_per_qualifying_appointment` | `send_reminders` command sends exactly one email per tomorrow's confirmed appointment |

### Property-Based Tests (Hypothesis)

Property-based tests use `hypothesis` with `django_test_case` integration. Each test runs a minimum of 100 iterations.

| Property | Test name | Hypothesis strategy |
|---|---|---|
| Property 1: Serialisation round-trip | `test_appointment_serialisation_round_trip` | Generate random `Appointment` field values |
| Property 2: Booked slots excluded | `test_booked_slots_excluded` | Generate random doctor, date, and availability windows |
| Property 3: Cancelled slots re-exposed | `test_cancelled_slots_reexposed` | Generate random appointments with `status='cancelled'` |
| Property 4: Duplicate booking rejected | `test_duplicate_booking_rejected` | Generate random valid booking data, submit twice |
| Property 5: Past-date booking rejected | `test_past_date_booking_rejected` | Generate random past dates |
| Property 6: Reminder email count | `test_reminder_email_count` | Generate random sets of appointments with varying dates and statuses |
| Property 7: `is_available` correctness | `test_is_available_correctness` | Generate random appointment dates, times, and statuses |
| Property 8: Theme toggle round-trip | `test_theme_toggle_round_trip` | Generate random initial theme values (`"light"`, `"dark"`) |
| Property 9: Phone validator | `test_phone_validator_property` | Generate random strings; verify acceptance/rejection matches regex |

**Tag format:** Each property test is tagged with a comment:
```python
# Feature: hospital-appointment-system, Property N: <property_text>
```

**Configuration:** `settings(max_examples=100)` applied to each `@given` decorator.

### Test Execution

```bash
python manage.py test appointments
```

For property-based tests only:
```bash
python manage.py test appointments.tests.PropertyTests
```
