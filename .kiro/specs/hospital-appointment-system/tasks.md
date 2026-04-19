# Implementation Plan: Hospital Appointment System

## Overview

Implement the complete, production-quality Hospital Appointment System on top of the existing Django skeleton. Tasks are ordered so each step builds on the previous: data models first, then auth, then core booking/cancellation logic, then the availability engine, then the reminder service, then the admin panel, then the Bootstrap 5.3 frontend, and finally deployment configuration and the full test suite.

The design document uses Python/Django throughout, so no language selection is required.

## Tasks

- [x] 1. Harden data models and generate migration
  - [x] 1.1 Add `phone_validator` regex function to `models.py` and apply it to `Doctor.phone` and `Patient.phone`
    - Regex: `^[0-9 \-\+]{7,15}$`; raise `ValidationError` on mismatch
    - _Requirements: 13.5_
  - [x] 1.2 Add `Meta.ordering` to `Doctor` (`['user__last_name', 'user__first_name']`) and fix `Appointment.Meta.ordering` to `['-appointment_date', '-appointment_time']`
    - _Requirements: 2.6, 6.1_
  - [x] 1.3 Add `to_dict()` method to `Appointment` that serialises all key fields to a plain dictionary
    - Fields: `doctor_id`, `patient_id`, `appointment_date` (ISO string), `appointment_time` (ISO string), `reason`, `status`
    - _Requirements: 14.6_
  - [x] 1.4 Fix `Appointment.is_available()` — import `datetime` correctly and add today-with-past-time check
    - _Requirements: 14.1_
  - [x] 1.5 Add `DoctorAvailability.clean()` that raises `ValidationError` when `end_time <= start_time`; change `slot_duration_minutes` to `PositiveIntegerField`
    - _Requirements: 3.2, 13.4_
  - [x] 1.6 Generate and apply a new migration for all model changes
    - Run `python manage.py makemigrations` then `python manage.py migrate`
    - _Requirements: 13.1, 13.4, 13.5_

- [x] 2. Implement user registration and authentication
  - [x] 2.1 Create `RegistrationForm` in `forms.py` — a `ModelForm` combining `User` fields (`username`, `first_name`, `last_name`, `email`, `password1`, `password2`) with `Patient` fields (`date_of_birth`, `phone`)
    - _Requirements: 1.1_
  - [x] 2.2 Implement `register_view` in `views.py` — on valid POST create `User` + `Patient` atomically, log the user in, redirect to `doctor_list`; on invalid POST re-render with errors
    - _Requirements: 1.2, 1.3, 1.4_
  - [x] 2.3 Implement `login_view` using `django.contrib.auth.views.LoginView` (or a thin wrapper) and `logout_view` that terminates the session and redirects to login
    - _Requirements: 1.5, 1.6, 1.7_
  - [x] 2.4 Add `LOGIN_URL = '/login/'` to `settings.py` so `@login_required` redirects preserve the `?next=` parameter
    - _Requirements: 1.8_
  - [x] 2.5 Wire auth URLs (`/register/`, `/login/`, `/logout/`) into `appointments/urls.py`
    - _Requirements: 1.1, 1.5, 1.7_
  - [x] 2.6 Create `templates/appointments/register.html` and `templates/appointments/login.html` with Bootstrap 5.3 form controls and validation feedback
    - _Requirements: 1.1, 8.1_

- [x] 3. Checkpoint — auth smoke test
  - Ensure registration, login, logout, and `@login_required` redirect all work end-to-end. Ask the user if questions arise.

- [x] 4. Implement the Availability Engine
  - [x] 4.1 Create `appointments/availability.py` with the `get_available_slots(doctor, days_ahead=30)` function
    - Algorithm: fetch `DoctorAvailability` records → for each of the next `days_ahead` days find matching weekday records → expand each record into `time` slots using `slot_duration_minutes` → subtract non-cancelled `Appointment` times → return `dict[date, list[time]]` with only dates that have ≥ 1 open slot
    - _Requirements: 3.3, 3.4_
  - [ ]* 4.2 Write property test for booked slots excluded from available slots (Property 2)
    - **Property 2: Booked slots are excluded from available slots**
    - **Validates: Requirements 3.3, 14.2**
    - Use `hypothesis` `@given` with random doctor/date/availability windows; assert that any non-cancelled appointment's time is absent from `get_available_slots()` output
    - Tag: `# Feature: hospital-appointment-system, Property 2: Booked slots excluded`
  - [ ]* 4.3 Write property test for cancelled slots re-exposed as available (Property 3)
    - **Property 3: Cancelled slots are re-exposed as available**
    - **Validates: Requirements 5.5, 3.3**
    - Use `hypothesis` `@given`; set appointment `status='cancelled'` and assert the time reappears in `get_available_slots()` output
    - Tag: `# Feature: hospital-appointment-system, Property 3: Cancelled slots re-exposed`
  - [ ]* 4.4 Write unit tests for slot computation
    - `test_slot_computation_excludes_booked` — non-cancelled appointment time absent from slots
    - `test_slot_computation_includes_cancelled` — cancelled appointment time present in slots
    - _Requirements: 14.2_

- [x] 5. Enhance the Booking Engine
  - [x] 5.1 Enhance `AppointmentForm.clean()` in `forms.py` to add two new validations:
    - Reject `appointment_date` in the past (raise `ValidationError`)
    - Verify `appointment_time` falls within a `DoctorAvailability` window for the corresponding weekday
    - _Requirements: 4.3, 4.4, 13.2, 13.3_
  - [x] 5.2 Update `book_appointment` view to accept optional `?doctor=<id>` query parameter and pre-populate the doctor field; remove the `get_or_create` Patient placeholder logic and use `get_object_or_404(Patient, user=request.user)` instead
    - _Requirements: 4.1, 4.2, 4.7_
  - [x] 5.3 Add `IntegrityError` handling in `book_appointment` view — catch `django.db.IntegrityError` on `appointment.save()` and convert to a user-facing error message
    - _Requirements: 4.5_
  - [ ]* 5.4 Write property test for duplicate booking always rejected (Property 4)
    - **Property 4: Duplicate booking is always rejected**
    - **Validates: Requirements 4.3, 4.5, 13.1**
    - Use `hypothesis` `@given` with random valid booking data; submit the same `(doctor, date, time)` twice and assert the second submission raises a validation error and no duplicate record is created
    - Tag: `# Feature: hospital-appointment-system, Property 4: Duplicate booking rejected`
  - [ ]* 5.5 Write property test for past-date booking always rejected (Property 5)
    - **Property 5: Past-date booking is always rejected**
    - **Validates: Requirements 4.4, 13.2**
    - Use `hypothesis` `@given` with random past dates; assert `AppointmentForm` is invalid and no record is created
    - Tag: `# Feature: hospital-appointment-system, Property 5: Past-date booking rejected`
  - [ ]* 5.6 Write integration tests for the booking flow
    - `test_booking_success` — valid POST creates `Appointment` with `status='confirmed'` and redirects to history
    - `test_booking_duplicate_slot` — duplicate POST returns form error "This time slot is already booked."
    - `test_booking_past_date` — past-date POST returns form error
    - _Requirements: 14.3_

- [x] 6. Implement appointment cancellation enhancements
  - [x] 6.1 Update `cancel_appointment` view to check `appointment.appointment_date < date.today()` before cancelling; if past, display an error message and do not update the record
    - _Requirements: 5.4_
  - [ ]* 6.2 Write integration tests for the cancellation flow
    - `test_cancellation_success` — owning patient POST sets status to `cancelled` and redirects
    - `test_cancellation_unauthorised` — different patient POST returns HTTP 404
    - `test_cancellation_past_date` — past appointment POST returns error without updating record
    - _Requirements: 14.4_

- [x] 7. Checkpoint — booking and cancellation
  - Ensure all booking validations, duplicate rejection, and cancellation guard-rails work correctly. Ask the user if questions arise.

- [x] 8. Enhance the Reminder Service
  - [x] 8.1 Wrap each `send_mail` call in `appointments/management/commands/send_reminders.py` with `try/except Exception as e`; log the error to stderr and continue processing remaining appointments
    - _Requirements: 7.4_
  - [x] 8.2 Add a guard before `send_mail` that skips appointments with an empty or missing patient email address, logging a warning
    - _Requirements: 7.4_
  - [x] 8.3 After the loop, write a summary line to `/tmp/reminders.log` in the format `"Sent N reminder(s) for YYYY-MM-DD"`
    - _Requirements: 7.6_
  - [ ]* 8.4 Write property test for reminder email count (Property 6)
    - **Property 6: Reminder emails sent for exactly tomorrow's confirmed appointments**
    - **Validates: Requirements 7.1, 7.2, 14.5**
    - Use `hypothesis` `@given` with random sets of appointments with varying dates and statuses; assert `send_reminders` sends exactly one email per appointment where `appointment_date == tomorrow` and `status == 'confirmed'`
    - Tag: `# Feature: hospital-appointment-system, Property 6: Reminder email count`
  - [ ]* 8.5 Write unit test for the Reminder Service
    - `test_reminder_sends_one_email_per_qualifying_appointment` — mock `send_mail`; verify call count equals number of tomorrow's confirmed appointments
    - _Requirements: 14.5_

- [x] 9. Customise the Admin Panel
  - [x] 9.1 Update `DoctorAdmin` in `admin.py` — set `list_display` to show full name, specialisation, and phone; confirm `search_fields` covers first name, last name, and specialisation
    - _Requirements: 2.2, 2.3, 10.1_
  - [x] 9.2 Update `PatientAdmin` — set `list_display` to show full name, date of birth, and phone; confirm `search_fields` covers first name and last name
    - _Requirements: 10.7, 10.8_
  - [x] 9.3 Update `AppointmentAdmin` — confirm `list_display`, `list_filter` (status, doctor, date), and `search_fields` (patient first name, doctor first name) match requirements
    - _Requirements: 10.2, 10.3, 10.4_
  - [x] 9.4 Update `DoctorAvailabilityAdmin` — confirm `list_display` shows doctor, day of week, start time, end time; confirm `list_filter` covers doctor and day of week
    - _Requirements: 10.5, 10.6_

- [x] 10. Rebuild the Bootstrap 5.3 frontend
  - [x] 10.1 Replace `templates/base.html` with a full Bootstrap 5.3 layout:
    - `<html data-bs-theme="light">` with Bootstrap 5.3 CDN (CSS + JS bundle) and Bootstrap Icons CDN
    - Collapsible navbar with hamburger toggle at `<992px`, auth-aware links, and theme toggle button (moon/sun icon)
    - Django messages rendered as dismissible Bootstrap alerts
    - Theme_Manager JavaScript block (read `localStorage`, apply theme before render, toggle handler, icon updater)
    - _Requirements: 8.1, 8.2, 8.3, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_
  - [x] 10.2 Create `templates/appointments/home.html` — Bootstrap carousel with exactly 3 slides, each with a heading and descriptive caption; wire a `/` home URL in `urls.py`
    - _Requirements: 8.6_
  - [x] 10.3 Rewrite `templates/appointments/doctor_list.html` — Bootstrap card grid (col-12 / col-md-6 / col-lg-4), Bootstrap Icons avatar, full name, specialisation, phone, email, and "View Availability" button per card
    - _Requirements: 2.5, 8.4, 8.7_
  - [x] 10.4 Rewrite `templates/appointments/doctor_availability.html` — call `get_available_slots()` in the view and pass the result to the template; group slots by date in ascending order; show "no availability" Bootstrap alert when no slots exist
    - _Requirements: 3.3, 3.4, 3.5_
  - [x] 10.5 Rewrite `templates/appointments/book_appointment.html` — Bootstrap form controls with `is-invalid` feedback classes; pre-populate doctor field from `?doctor=<id>`
    - _Requirements: 4.1, 4.7, 8.1, 13.6_
  - [x] 10.6 Rewrite `templates/appointments/patient_history.html` — `table-responsive` wrapper, colour-coded rows (`table-danger` for cancelled, `table-success` for completed), "No appointments found." empty state, Cancel action button with Bootstrap Icons
    - _Requirements: 5.1, 6.1, 6.2, 6.3, 6.4, 8.5, 8.7_
  - [x] 10.7 Rewrite `templates/appointments/cancel_appointment.html` — Bootstrap confirmation card with danger button and "Go back" secondary button
    - _Requirements: 5.2, 8.1_

- [x] 11. Checkpoint — full UI walkthrough
  - Ensure all pages render correctly with Bootstrap 5.3, the theme toggle persists across page loads, and the navbar collapses on narrow viewports. Ask the user if questions arise.

- [ ] 12. Implement model-level correctness tests
  - [ ] 12.1 Write unit tests for `Appointment.is_available()` in `appointments/tests.py`
    - `test_is_available_past_date` — returns `False` for a past date
    - `test_is_available_cancelled` — returns `False` for a cancelled appointment
    - `test_is_available_future_confirmed` — returns `True` for a future confirmed appointment
    - _Requirements: 14.1_
  - [ ]* 12.2 Write property test for `is_available` correctness (Property 7)
    - **Property 7: `is_available` correctly reflects appointment state**
    - **Validates: Requirements 14.1**
    - Use `hypothesis` `@given` with random dates, times, and statuses; assert `is_available()` returns `False` iff `status == 'cancelled'` or date is in the past (or today with past time), `True` otherwise
    - Tag: `# Feature: hospital-appointment-system, Property 7: is_available correctness`
  - [ ]* 12.3 Write property test for appointment serialisation round-trip (Property 1)
    - **Property 1: Appointment serialisation round-trip**
    - **Validates: Requirements 14.6**
    - Use `hypothesis` `@given` with random valid `Appointment` field values; call `to_dict()` and reconstruct; assert all fields are identical
    - Tag: `# Feature: hospital-appointment-system, Property 1: Serialisation round-trip`
  - [ ] 12.4 Write unit tests for `phone_validator`
    - `test_phone_validator_valid` — valid strings (e.g., `"+44 7911 123456"`) pass without error
    - `test_phone_validator_invalid` — strings with letters, too short, or too long raise `ValidationError`
    - _Requirements: 13.5_
  - [ ]* 12.5 Write property test for phone validator (Property 9)
    - **Property 9: Whitespace-only and invalid phone numbers are rejected**
    - **Validates: Requirements 13.5**
    - Use `hypothesis` `@given` with random strings; assert acceptance/rejection matches the regex `^[0-9 \-\+]{7,15}$`
    - Tag: `# Feature: hospital-appointment-system, Property 9: Phone validator`
  - [ ] 12.6 Write unit test for `DoctorAvailability.clean()` — assert `ValidationError` raised when `end_time <= start_time`
    - _Requirements: 3.2, 13.4_

- [ ] 13. Implement theme toggle property test
  - [ ]* 13.1 Write property test for theme toggle idempotent round-trip (Property 8)
    - **Property 8: Theme toggle is idempotent round-trip**
    - **Validates: Requirements 9.2, 9.3**
    - Use `hypothesis` `@given` with random initial theme values (`"light"`, `"dark"`); simulate two toggles in Python logic and assert the final value equals the initial value
    - Tag: `# Feature: hospital-appointment-system, Property 8: Theme toggle round-trip`

- [ ] 14. Add deployment and production configuration
  - [ ] 14.1 Update `settings.py` to support `DATABASE_URL` environment variable — use `dj-database-url` to switch to PostgreSQL when the variable is set, otherwise keep SQLite
    - _Requirements: 12.1, 12.2_
  - [ ] 14.2 Add `whitenoise` middleware to `MIDDLEWARE` (after `SecurityMiddleware`) and set `STATIC_ROOT` and `STATICFILES_STORAGE` for production static file serving
    - _Requirements: 12.3_
  - [ ] 14.3 Update `settings.py` to read `SECRET_KEY` from the `SECRET_KEY` environment variable (fall back to the insecure default only when `DEBUG=True`)
    - _Requirements: 11.7_
  - [ ] 14.4 Create `requirements.txt` with pinned versions for all dependencies: `Django`, `django-crontab`, `gunicorn`, `psycopg2-binary`, `hypothesis`, `dj-database-url`, `whitenoise`
    - _Requirements: 12.4_
  - [ ] 14.5 Create `Dockerfile` — Python 3.12 base image, copy project, install `requirements.txt`, run `python manage.py migrate`, expose port 8000, start Gunicorn on `0.0.0.0:8000`
    - _Requirements: 12.5_
  - [ ] 14.6 Create `docker-compose.yml` — `web` service (build from `Dockerfile`) and `db` service (PostgreSQL image); set `DATABASE_URL` env var pointing to the `db` service
    - _Requirements: 12.5_

- [ ] 15. Final checkpoint — full test suite
  - Run `python manage.py test appointments` and ensure all tests pass. Ask the user if questions arise.

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP
- Each task references specific requirements for traceability
- Property-based tests use `hypothesis` with `settings(max_examples=100)` on each `@given` decorator
- Unit tests and property tests are complementary — both live in `appointments/tests.py`
- Checkpoints at tasks 3, 7, 11, and 15 provide incremental validation gates
- The `get_available_slots()` helper in `appointments/availability.py` is the single source of truth for open slot computation; both the availability page view and the booking form validation must use it
