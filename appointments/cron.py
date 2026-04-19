from django.core.management import call_command

def send_reminders():
    call_command('send_reminders')
