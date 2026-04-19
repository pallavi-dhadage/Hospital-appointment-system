from django.shortcuts import render, get_object_or_404, redirect
from django.contrib.auth.decorators import login_required
from django.contrib.auth import login, logout
from django.contrib.auth.views import LoginView
from django.contrib import messages
from django.utils import timezone
from django.db import transaction, IntegrityError
from .models import Doctor, Appointment, Patient
from .forms import AppointmentForm, CancelAppointmentForm, RegistrationForm
from datetime import date

def register_view(request):
    if request.method == 'POST':
        form = RegistrationForm(request.POST)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save()
                    # Log the user in
                    login(request, user)
                    messages.success(request, 'Registration successful! You are now logged in.')
                    return redirect('doctor_list')
            except Exception as e:
                messages.error(request, f'Registration failed: {str(e)}')
        else:
            messages.error(request, 'Please correct the errors below.')
    else:
        form = RegistrationForm()
    
    return render(request, 'appointments/register.html', {'form': form})

class CustomLoginView(LoginView):
    """Custom login view that redirects to doctor_list on successful login."""
    template_name = 'appointments/login.html'
    
    def get_success_url(self):
        # Use the 'next' parameter if provided, otherwise redirect to doctor_list
        next_url = self.request.GET.get('next')
        if next_url:
            return next_url
        return '/'

def logout_view(request):
    """Logout view that terminates the session and redirects to login page."""
    logout(request)
    messages.success(request, 'You have been logged out successfully.')
    return redirect('login')

def doctor_list(request):
    doctors = Doctor.objects.all()
    return render(request, 'appointments/doctor_list.html', {'doctors': doctors})

@login_required
def book_appointment(request):
    # Get the patient profile for the logged-in user
    patient = get_object_or_404(Patient, user=request.user)
    
    # Check for optional doctor parameter in query string
    doctor_id = request.GET.get('doctor')
    initial_data = {}
    
    if doctor_id:
        try:
            doctor = Doctor.objects.get(id=doctor_id)
            initial_data['doctor'] = doctor
        except Doctor.DoesNotExist:
            # If doctor doesn't exist, just continue without pre-population
            pass

    if request.method == 'POST':
        form = AppointmentForm(request.POST)
        if form.is_valid():
            try:
                appointment = form.save(commit=False)
                appointment.patient = patient
                appointment.status = 'confirmed'   # auto-confirm for demo
                appointment.save()
                messages.success(request, f'Appointment booked for {appointment.appointment_date} at {appointment.appointment_time}')
                return redirect('patient_history')
            except IntegrityError:
                # Handle duplicate booking attempts (unique constraint violation)
                messages.error(request, 'This time slot is already booked. Please choose a different time.')
                # Re-render the form with the submitted data
                return render(request, 'appointments/book_appointment.html', {'form': form})
    else:
        form = AppointmentForm(initial=initial_data)

    return render(request, 'appointments/book_appointment.html', {'form': form})

@login_required
def cancel_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, id=appointment_id, patient__user=request.user)
    if request.method == 'POST':
        # Check if appointment is in the past
        if appointment.appointment_date < date.today():
            messages.error(request, 'Cannot cancel appointments that have already passed.')
            return redirect('patient_history')
        
        appointment.status = 'cancelled'
        appointment.save()
        messages.success(request, 'Appointment cancelled successfully.')
        return redirect('patient_history')
    return render(request, 'appointments/cancel_appointment.html', {'appointment': appointment})

@login_required
def patient_history(request):
    patient = get_object_or_404(Patient, user=request.user)
    appointments = patient.appointments.all().order_by('-appointment_date', '-appointment_time')
    return render(request, 'appointments/patient_history.html', {
        'appointments': appointments,
        'today': date.today()
    })

def doctor_availability_view(request, doctor_id):
    doctor = get_object_or_404(Doctor, id=doctor_id)
    # Use the availability engine to get available slots
    from .availability import get_available_slots
    available_slots = get_available_slots(doctor, days_ahead=30)
    return render(request, 'appointments/doctor_availability.html', {
        'doctor': doctor,
        'available_slots': available_slots
    })

def home_view(request):
    """Home page view with carousel and features."""
    return render(request, 'appointments/home.html')
