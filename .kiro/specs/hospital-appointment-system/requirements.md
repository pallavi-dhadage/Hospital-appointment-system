# Requirements Document

## Introduction

The Hospital Appointment System is a full-stack web application that enables patients to discover doctors, book and manage appointments, and receive automated email reminders. Doctors and administrators can manage availability, review schedules, and oversee all records through a customised admin panel. The system is built with Django 5.x (Python 3.12), Bootstrap 5.3, and is designed to run on SQLite in development and PostgreSQL in production, with Gunicorn + Nginx for deployment.

The existing codebase provides a working skeleton: models for `Doctor`, `Patient`, `Appointment`, and `DoctorAvailability` are defined; basic views for listing doctors, booking, cancelling, and viewing patient history exist; a `send_reminders` management command is in place; and a minimal base template is wired up. This spec covers the complete, production-quality implementation of all features described below.

---

## Glossary

- **System**: The Hospital Appointment System web application as a whole.
- **Booking_Engine**: The Django view and form layer responsible for creating and validating appointment records.
- **Availability_Engine**: The component that computes open time slots from `DoctorAvailability` records and existing `Appointment` records.
- **Reminder_Service**: The Django management command (`send_reminders`) and cron integration that dispatches email reminders.
- **Admin_Panel**: Django's built-in admin interface, customised for this project.
- **Auth_System**: Django's built-in authentication framework (login, logout, registration, password management).
- **Theme_Manager**: The client-side JavaScript module that controls dark/light theme toggling and persists the preference in `localStorage`.
- **Doctor**: A registered medical professional with a `Doctor` profile linked to a Django `User` account.
- **Patient**: A registered user with a `Patient` profile linked to a Django `User` account.
- **Appointment**: A record linking a `Patient` to a `Doctor` at a specific date and time, with a status of `pending`, `confirmed`, `cancelled`, or `completed`.
- **DoctorAvailability**: A recurring weekly schedule record for a `Doctor`, specifying a day of the week, start time, end time, and slot duration in minutes.
- **Time_Slot**: A discrete bookable interval derived from a `DoctorAvailability` record (e.g., 09:00–09:30).
- **Reminder_Email**: An automated email sent to a `Patient` the day before a `confirmed` `Appointment`.
- **CSRF_Token**: Django's cross-site request forgery protection token included in every state-changing form.

---

## Requirements

### Requirement 1: User Registration and Authentication

**User Story:** As a visitor, I want to register as a patient and log in to the system, so that I can book and manage my appointments securely.

#### Acceptance Criteria

1. THE Auth_System SHALL provide a patient self-registration page that collects username, first name, last name, email, password, date of birth, and phone number.
2. WHEN a visitor submits the registration form with valid data, THE Auth_System SHALL create a Django `User` account and a linked `Patient` profile in a single atomic database transaction.
3. IF a visitor submits the registration form with a username that already exists, THEN THE Auth_System SHALL display a field-level validation error and SHALL NOT create any new records.
4. IF a visitor submits the registration form with a password that fails Django's built-in password validators, THEN THE Auth_System SHALL display a descriptive error message listing each violated rule.
5. WHEN a registered user submits valid credentials on the login page, THE Auth_System SHALL authenticate the user and redirect to the doctor list page.
6. IF a user submits invalid credentials on the login page, THEN THE Auth_System SHALL display an error message and SHALL NOT authenticate the user.
7. WHEN an authenticated user clicks the logout action, THE Auth_System SHALL terminate the session and redirect to the login page.
8. WHILE a user is not authenticated, THE System SHALL redirect any request to a login-required URL to the login page, preserving the original URL as the `next` parameter.

---

### Requirement 2: Doctor Profile Management

**User Story:** As an administrator, I want to manage doctor profiles, so that patients can discover available doctors and their contact details.

#### Acceptance Criteria

1. THE Admin_Panel SHALL allow administrators to create, read, update, and delete `Doctor` records, each linked to a Django `User` account.
2. THE Admin_Panel SHALL display `Doctor` list columns for full name, specialisation, and phone number.
3. THE Admin_Panel SHALL support searching `Doctor` records by first name, last name, and specialisation.
4. WHEN a `Doctor` record is deleted, THE System SHALL cascade-delete all associated `DoctorAvailability` and `Appointment` records.
5. THE System SHALL expose a public doctor list page that displays all registered doctors as Bootstrap 5 cards, each showing the doctor's avatar icon, full name, specialisation, phone number, email address, and a "View Availability" button.
6. WHEN a visitor or authenticated user views the doctor list page, THE System SHALL render all `Doctor` records ordered alphabetically by last name.

---

### Requirement 3: Doctor Availability Management

**User Story:** As an administrator, I want to define recurring weekly availability slots for each doctor, so that the booking engine can present only valid, open time slots to patients.

#### Acceptance Criteria

1. THE Admin_Panel SHALL allow administrators to create, read, update, and delete `DoctorAvailability` records specifying doctor, day of week, start time, end time, and slot duration in minutes.
2. IF an administrator attempts to save a `DoctorAvailability` record where `end_time` is not after `start_time`, THEN THE Admin_Panel SHALL display a validation error and SHALL NOT save the record.
3. WHEN a patient views a doctor's availability page, THE Availability_Engine SHALL compute and display all open `Time_Slot` values for the next 30 days by expanding each `DoctorAvailability` record into individual slots and excluding slots already occupied by a non-cancelled `Appointment`.
4. WHEN a patient views a doctor's availability page, THE System SHALL group displayed `Time_Slot` values by date and sort them in ascending chronological order.
5. IF a `Doctor` has no `DoctorAvailability` records, THEN THE System SHALL display a message stating that no availability has been configured for that doctor.

---

### Requirement 4: Appointment Booking

**User Story:** As an authenticated patient, I want to book an appointment with a doctor at an available time slot, so that I can receive medical care.

#### Acceptance Criteria

1. WHILE a user is authenticated as a `Patient`, THE Booking_Engine SHALL present a booking form allowing selection of doctor, appointment date, appointment time, and an optional reason.
2. WHEN a patient submits the booking form with a valid doctor, date, and time, THE Booking_Engine SHALL create an `Appointment` record with status `confirmed` and redirect the patient to the patient history page with a success message.
3. IF a patient submits the booking form for a date and time slot that is already occupied by a non-cancelled `Appointment` for the same doctor, THEN THE Booking_Engine SHALL display a validation error stating "This time slot is already booked." and SHALL NOT create a duplicate record.
4. IF a patient submits the booking form with an `appointment_date` in the past, THEN THE Booking_Engine SHALL display a validation error and SHALL NOT create the record.
5. THE Booking_Engine SHALL enforce the database-level unique constraint on `(doctor, appointment_date, appointment_time)` as a final safeguard against race conditions.
6. WHEN a patient submits the booking form, THE System SHALL include a valid CSRF_Token in the request; IF the token is absent or invalid, THEN THE System SHALL reject the request with HTTP 403.
7. WHERE the booking form is rendered, THE System SHALL pre-populate the doctor field when the patient navigates to the booking page from a specific doctor's availability page.

---

### Requirement 5: Appointment Cancellation

**User Story:** As an authenticated patient, I want to cancel a future appointment, so that the time slot becomes available for other patients.

#### Acceptance Criteria

1. WHILE a user is authenticated as a `Patient`, THE System SHALL display a "Cancel" action for each `Appointment` that has a status other than `cancelled` and an `appointment_date` on or after today's date.
2. WHEN a patient confirms cancellation of an appointment, THE System SHALL update the `Appointment` status to `cancelled`, display a success message, and redirect to the patient history page.
3. IF a patient attempts to cancel an `Appointment` that belongs to a different patient, THEN THE System SHALL return HTTP 404 and SHALL NOT modify the record.
4. IF a patient attempts to cancel an `Appointment` whose `appointment_date` is in the past, THEN THE System SHALL display an error message and SHALL NOT update the record.
5. WHEN an `Appointment` status is set to `cancelled`, THE Availability_Engine SHALL treat the corresponding `Time_Slot` as available for future bookings.

---

### Requirement 6: Patient Appointment History

**User Story:** As an authenticated patient, I want to view all my past and future appointments in one place, so that I can track my medical history and upcoming visits.

#### Acceptance Criteria

1. WHILE a user is authenticated as a `Patient`, THE System SHALL display a history page listing all `Appointment` records associated with that patient, ordered by `appointment_date` descending and `appointment_time` descending.
2. THE System SHALL render each `Appointment` row with the doctor's full name, appointment date, appointment time, reason, and status.
3. THE System SHALL apply colour-coded row styling: rows with status `cancelled` SHALL use a red background class; rows with status `completed` SHALL use a green background class.
4. IF the patient has no `Appointment` records, THEN THE System SHALL display a message stating "No appointments found."
5. WHILE a user is not authenticated, THE System SHALL redirect any request to the patient history URL to the login page.

---

### Requirement 7: Email Reminder Notifications

**User Story:** As a patient, I want to receive an email reminder the day before my confirmed appointment, so that I do not miss my scheduled visit.

#### Acceptance Criteria

1. THE Reminder_Service SHALL query all `Appointment` records with `appointment_date` equal to tomorrow's date and `status` equal to `confirmed`.
2. WHEN the Reminder_Service processes a qualifying `Appointment`, THE Reminder_Service SHALL send an email to the patient's registered email address containing the doctor's full name, appointment date, appointment time, and reason.
3. THE Reminder_Service SHALL use `noreply@hospital.com` as the sender address for all reminder emails.
4. IF the patient's email address is empty or invalid, THEN THE Reminder_Service SHALL log the error and continue processing remaining appointments without raising an unhandled exception.
5. THE System SHALL schedule the Reminder_Service to execute once per minute via `django-crontab` using the cron expression `*/1 * * * *`.
6. WHEN the Reminder_Service completes execution, THE Reminder_Service SHALL write a summary line to `/tmp/reminders.log` stating the number of reminders sent and the target date.

---

### Requirement 8: Responsive Bootstrap 5 Frontend

**User Story:** As a user on any device, I want the interface to be responsive and visually consistent, so that I can use the system comfortably on desktop, tablet, and mobile.

#### Acceptance Criteria

1. THE System SHALL use Bootstrap 5.3 grid and component classes for all pages, ensuring the layout adapts to viewport widths of 320 px and above.
2. THE System SHALL render a collapsible Bootstrap navbar on all pages that collapses to a hamburger menu on viewports narrower than 992 px.
3. THE System SHALL display Bootstrap alert components for all Django messages framework notifications, with each alert including a dismiss button.
4. THE System SHALL render the doctor list as Bootstrap 5 cards in a responsive grid (one column on mobile, two on tablet, three on desktop).
5. THE System SHALL render all data tables with `table-responsive` wrapper so that tables scroll horizontally on narrow viewports.
6. THE System SHALL include a Bootstrap 5 image carousel on the homepage with exactly three slides, each containing a heading and a descriptive caption.
7. THE System SHALL use Bootstrap Icons for all iconographic elements including the doctor avatar, navigation icons, and action buttons.

---

### Requirement 9: Dark/Light Theme Toggle

**User Story:** As a user, I want to switch between dark and light themes, so that I can use the application comfortably in different lighting conditions.

#### Acceptance Criteria

1. THE Theme_Manager SHALL render a theme toggle button in the navbar on every page.
2. WHEN a user clicks the theme toggle button, THE Theme_Manager SHALL switch the active Bootstrap theme between `light` and `dark` by updating the `data-bs-theme` attribute on the `<html>` element.
3. WHEN a user activates a theme, THE Theme_Manager SHALL persist the selected theme value (`"light"` or `"dark"`) in `localStorage` under the key `"theme"`.
4. WHEN a page loads, THE Theme_Manager SHALL read the `"theme"` key from `localStorage` and apply the stored theme before the first render, preventing a flash of unstyled content.
5. IF no theme preference is stored in `localStorage`, THEN THE Theme_Manager SHALL default to the `"light"` theme.
6. WHEN the active theme is `"dark"`, THE Theme_Manager SHALL display a sun icon on the toggle button; WHEN the active theme is `"light"`, THE Theme_Manager SHALL display a moon icon.

---

### Requirement 10: Customised Admin Panel

**User Story:** As an administrator, I want a fully customised Django admin interface, so that I can efficiently manage all system entities.

#### Acceptance Criteria

1. THE Admin_Panel SHALL register `Doctor`, `Patient`, `Appointment`, and `DoctorAvailability` models with custom `ModelAdmin` classes.
2. THE Admin_Panel SHALL display `Appointment` list columns for doctor, patient, appointment date, appointment time, and status.
3. THE Admin_Panel SHALL provide list filters on the `Appointment` changelist for status, doctor, and appointment date.
4. THE Admin_Panel SHALL support searching `Appointment` records by patient first name and doctor first name.
5. THE Admin_Panel SHALL display `DoctorAvailability` list columns for doctor, day of week, start time, and end time.
6. THE Admin_Panel SHALL provide a list filter on the `DoctorAvailability` changelist for doctor and day of week.
7. THE Admin_Panel SHALL display `Patient` list columns for full name, date of birth, and phone number.
8. THE Admin_Panel SHALL support searching `Patient` records by first name and last name.

---

### Requirement 11: Security Hardening

**User Story:** As a system operator, I want the application to enforce Django's built-in security protections, so that patient data and system integrity are preserved.

#### Acceptance Criteria

1. THE System SHALL enable `CsrfViewMiddleware` in `MIDDLEWARE` for all state-changing requests.
2. THE System SHALL enable `XFrameOptionsMiddleware` in `MIDDLEWARE` to prevent clickjacking.
3. THE System SHALL enable `SecurityMiddleware` in `MIDDLEWARE` to enforce HTTPS-related headers in production.
4. THE System SHALL store all passwords using Django's default PBKDF2 password hasher; plaintext passwords SHALL NOT be stored.
5. THE System SHALL use Django's ORM for all database queries, preventing raw SQL injection.
6. WHEN deployed to production, THE System SHALL set `DEBUG` to `False` and SHALL define `ALLOWED_HOSTS` with the production domain.
7. WHEN deployed to production, THE System SHALL replace the insecure `SECRET_KEY` value with a value loaded from an environment variable.

---

### Requirement 12: Database and Deployment Configuration

**User Story:** As a developer, I want clear database and deployment configuration, so that the application can be promoted from development to production without code changes.

#### Acceptance Criteria

1. THE System SHALL use SQLite as the default database engine when the `DATABASE_URL` environment variable is not set.
2. WHEN the `DATABASE_URL` environment variable is set, THE System SHALL configure Django to connect to a PostgreSQL database using the provided URL.
3. THE System SHALL serve static files via `whitenoise` or a configured `STATIC_ROOT` directory when running under Gunicorn.
4. THE System SHALL include a `requirements.txt` file listing all Python dependencies with pinned versions, including `Django`, `django-crontab`, `gunicorn`, and `psycopg2-binary`.
5. WHERE Docker deployment is used, THE System SHALL provide a `Dockerfile` and `docker-compose.yml` that build the application image, run database migrations, and start Gunicorn on port 8000.

---

### Requirement 13: Data Integrity and Validation

**User Story:** As a system operator, I want all data entering the system to be validated at both the form and database levels, so that the database remains consistent.

#### Acceptance Criteria

1. THE System SHALL enforce the unique constraint `(doctor, appointment_date, appointment_time)` at the database level via `Meta.unique_together` on the `Appointment` model.
2. THE Booking_Engine SHALL validate that `appointment_date` is not in the past before saving an `Appointment` record.
3. THE Booking_Engine SHALL validate that the selected `appointment_time` falls within a `DoctorAvailability` slot for the corresponding day of week before saving an `Appointment` record.
4. THE System SHALL validate that `DoctorAvailability.end_time` is strictly greater than `DoctorAvailability.start_time` at the model or form level.
5. THE System SHALL validate that `Patient.phone` and `Doctor.phone` contain between 7 and 15 characters consisting only of digits, spaces, hyphens, and plus signs.
6. IF any form validation fails, THEN THE System SHALL re-render the form with all previously entered values preserved and field-level error messages displayed adjacent to the offending field.

---

### Requirement 14: Automated Testing

**User Story:** As a developer, I want a comprehensive test suite, so that regressions are caught before deployment.

#### Acceptance Criteria

1. THE System SHALL include unit tests for the `Appointment` model's `is_available` method covering past dates, cancelled status, and future confirmed appointments.
2. THE System SHALL include unit tests for the `Availability_Engine`'s slot computation logic, verifying that booked slots are excluded and available slots are returned.
3. THE System SHALL include integration tests for the booking flow: a successful booking, a duplicate slot rejection, and a past-date rejection.
4. THE System SHALL include integration tests for the cancellation flow: a successful cancellation and an unauthorised cancellation attempt.
5. THE System SHALL include a unit test for the `Reminder_Service` verifying that exactly one email is sent per qualifying `confirmed` appointment scheduled for tomorrow.
6. FOR ALL valid `Appointment` objects, serialising the appointment to a dictionary and reconstructing an equivalent object SHALL produce a record with identical field values (round-trip property).
