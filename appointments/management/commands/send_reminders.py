from django.core.management.base import BaseCommand
from django.core.mail import send_mail
from django.utils import timezone
from appointments.models import Appointment
from datetime import date, timedelta
import sys

class Command(BaseCommand):
    help = 'Send email reminders for tomorrow\'s appointments'

    def handle(self, *args, **options):
        tomorrow = date.today() + timedelta(days=1)
        appointments = Appointment.objects.filter(
            appointment_date=tomorrow,
            status='confirmed'
        )
        count = 0
        for appt in appointments:
            # Check if patient has an email address
            patient_email = appt.patient.user.email
            if not patient_email or patient_email.strip() == '':
                self.stderr.write(f"Warning: Patient {appt.patient.user.get_full_name()} has no email address, skipping appointment {appt.id}")
                continue
            
            subject = 'Appointment Reminder'
            message = f"""
            Dear {appt.patient.user.get_full_name()},

            This is a reminder of your appointment with Dr. {appt.doctor.user.get_full_name()}
            on {appt.appointment_date} at {appt.appointment_time}.

            Reason: {appt.reason}

            Please arrive on time.

            Thank you.
            """
            try:
                send_mail(
                    subject,
                    message,
                    'noreply@hospital.com',
                    [patient_email],
                    fail_silently=False,
                )
                count += 1
            except Exception as e:
                self.stderr.write(f"Error sending reminder for appointment {appt.id}: {str(e)}")
                # Continue processing remaining appointments
        
        # Write summary to log file
        try:
            with open('/tmp/reminders.log', 'a') as log_file:
                log_file.write(f"Sent {count} reminder(s) for {tomorrow}\n")
        except Exception as e:
            self.stderr.write(f"Error writing to log file: {str(e)}")
        
        self.stdout.write(f"Sent {count} reminder(s) for {tomorrow}")
