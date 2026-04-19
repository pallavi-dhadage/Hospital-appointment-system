from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm
from datetime import date
from .models import Appointment, Patient, Doctor, DoctorAvailability

class RegistrationForm(UserCreationForm):
    first_name = forms.CharField(
        max_length=30, 
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    last_name = forms.CharField(
        max_length=30, 
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    email = forms.EmailField(
        required=True,
        widget=forms.EmailInput(attrs={'class': 'form-control'})
    )
    date_of_birth = forms.DateField(
        required=True,
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'})
    )
    phone = forms.CharField(
        max_length=15, 
        required=True,
        widget=forms.TextInput(attrs={'class': 'form-control'})
    )
    
    class Meta:
        model = User
        fields = ['username', 'first_name', 'last_name', 'email', 'password1', 'password2', 'date_of_birth', 'phone']
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Add Bootstrap classes to password fields
        self.fields['password1'].widget.attrs.update({'class': 'form-control'})
        self.fields['password2'].widget.attrs.update({'class': 'form-control'})
    
    def save(self, commit=True):
        # Create User first
        user = super().save(commit=False)
        user.first_name = self.cleaned_data['first_name']
        user.last_name = self.cleaned_data['last_name']
        user.email = self.cleaned_data['email']
        
        if commit:
            user.save()
            # Create Patient profile
            Patient.objects.create(
                user=user,
                date_of_birth=self.cleaned_data['date_of_birth'],
                phone=self.cleaned_data['phone']
            )
        return user

class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ['doctor', 'appointment_date', 'appointment_time', 'reason']
        widgets = {
            'appointment_date': forms.DateInput(attrs={'type': 'date'}),
            'appointment_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Only show doctors that have at least one availability (you can enhance)
        self.fields['doctor'].queryset = Doctor.objects.all()

    def clean(self):
        cleaned_data = super().clean()
        doctor = cleaned_data.get('doctor')
        appointment_date = cleaned_data.get('appointment_date')
        appointment_time = cleaned_data.get('appointment_time')

        if doctor and appointment_date and appointment_time:
            # 1. Reject appointment_date in the past
            if appointment_date < date.today():
                raise forms.ValidationError("Cannot book appointments in the past.")
            
            # 2. Verify appointment_time falls within a DoctorAvailability window for the corresponding weekday
            # Get the weekday (Monday=0, Sunday=6)
            weekday = appointment_date.weekday()
            
            # Check if doctor has availability for this weekday
            availabilities = DoctorAvailability.objects.filter(
                doctor=doctor,
                day_of_week=weekday
            )
            
            if not availabilities.exists():
                raise forms.ValidationError(
                    f"Doctor {doctor} is not available on {appointment_date.strftime('%A')}s."
                )
            
            # Check if the time falls within any availability window
            time_in_range = False
            for availability in availabilities:
                if availability.start_time <= appointment_time <= availability.end_time:
                    time_in_range = True
                    break
            
            if not time_in_range:
                raise forms.ValidationError(
                    f"Time {appointment_time.strftime('%H:%M')} is outside the doctor's availability hours."
                )
            
            # 3. Check if slot is already taken (existing validation)
            if Appointment.objects.filter(doctor=doctor, appointment_date=appointment_date,
                                          appointment_time=appointment_time).exclude(status='cancelled').exists():
                raise forms.ValidationError("This time slot is already booked.")
        return cleaned_data

class CancelAppointmentForm(forms.Form):
    appointment_id = forms.IntegerField(widget=forms.HiddenInput)
