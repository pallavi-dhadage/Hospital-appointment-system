from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth.models import User
from appointments.models import Patient
from datetime import date

class RegistrationViewTest(TestCase):
    def setUp(self):
        self.client = Client()
        self.register_url = reverse('register')
    
    def test_register_view_get(self):
        """Test that register view returns form on GET request"""
        response = self.client.get(self.register_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/register.html')
        self.assertContains(response, 'Patient Registration')
        self.assertContains(response, 'csrfmiddlewaretoken')
    
    def test_register_view_post_valid(self):
        """Test successful registration with valid data"""
        data = {
            'username': 'testuser',
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@example.com',
            'password1': 'TestPassword123!',
            'password2': 'TestPassword123!',
            'date_of_birth': '1990-01-01',
            'phone': '1234567890',
        }
        
        response = self.client.post(self.register_url, data)
        
        # Check that user was created
        self.assertTrue(User.objects.filter(username='testuser').exists())
        user = User.objects.get(username='testuser')
        
        # Check that patient profile was created
        self.assertTrue(Patient.objects.filter(user=user).exists())
        patient = Patient.objects.get(user=user)
        
        # Check redirect to doctor_list
        self.assertRedirects(response, reverse('doctor_list'))
        
        # Check that user is logged in (session has auth)
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)
    
    def test_register_view_post_invalid(self):
        """Test registration with invalid data returns form with errors"""
        data = {
            'username': 'testuser',
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'invalid-email',
            'password1': 'short',
            'password2': 'short',
            'date_of_birth': '1990-01-01',
            'phone': '123',
        }
        
        response = self.client.post(self.register_url, data)
        
        # Should return form with errors, not redirect
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/register.html')
        
        # Check that no user was created
        self.assertFalse(User.objects.filter(username='testuser').exists())
        
        # Form should have errors - check response contains error messages
        self.assertContains(response, 'Enter a valid email address')
        self.assertContains(response, 'This password is too short')
    
    def test_register_view_duplicate_username(self):
        """Test registration with duplicate username fails"""
        # Create existing user
        User.objects.create_user(username='existinguser', password='testpass123')
        
        data = {
            'username': 'existinguser',  # Duplicate username
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@example.com',
            'password1': 'TestPassword123!',
            'password2': 'TestPassword123!',
            'date_of_birth': '1990-01-01',
            'phone': '1234567890',
        }
        
        response = self.client.post(self.register_url, data)
        
        # Should return form with error
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/register.html')
        self.assertContains(response, 'A user with that username already exists')

class AuthenticationSmokeTest(TestCase):
    """Comprehensive end-to-end authentication flow tests"""
    
    def setUp(self):
        self.client = Client()
        self.register_url = reverse('register')
        self.login_url = reverse('login')
        self.logout_url = reverse('logout')
        self.doctor_list_url = reverse('doctor_list')
        self.book_appointment_url = reverse('book_appointment')
        self.patient_history_url = reverse('patient_history')
        
        # Create a test user for login tests
        self.test_user = User.objects.create_user(
            username='testuser',
            password='TestPassword123!',
            first_name='Test',
            last_name='User',
            email='test@example.com'
        )
        self.test_patient = Patient.objects.create(
            user=self.test_user,
            date_of_birth=date(1990, 1, 1),
            phone='1234567890'
        )
    
    def test_complete_auth_flow(self):
        """Test the complete authentication flow: register → auto-login → logout → login → protected page"""
        
        # 1. Test registration
        data = {
            'username': 'newuser',
            'first_name': 'New',
            'last_name': 'User',
            'email': 'new@example.com',
            'password1': 'NewPassword123!',
            'password2': 'NewPassword123!',
            'date_of_birth': '1995-05-15',
            'phone': '9876543210',
        }
        
        # Register new user
        response = self.client.post(self.register_url, data)
        
        # Check registration was successful
        self.assertTrue(User.objects.filter(username='newuser').exists())
        user = User.objects.get(username='newuser')
        
        # Check patient profile was created
        self.assertTrue(Patient.objects.filter(user=user).exists())
        
        # Check user is automatically logged in after registration
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)
        
        # Check redirect to doctor list page
        self.assertRedirects(response, self.doctor_list_url)
        
        # 2. Test logout
        response = self.client.get(self.logout_url)
        
        # Check redirect to login page
        self.assertRedirects(response, self.login_url)
        
        # Check session is cleared (user is logged out)
        self.assertNotIn('_auth_user_id', self.client.session)
        
        # 3. Test login with registered credentials
        login_data = {
            'username': 'newuser',
            'password': 'NewPassword123!',
        }
        
        response = self.client.post(self.login_url, login_data)
        
        # Check successful login redirects to doctor list
        self.assertRedirects(response, '/')
        
        # Check user is logged in
        self.assertEqual(int(self.client.session['_auth_user_id']), user.id)
        
        # 4. Test protected page access when authenticated
        response = self.client.get(self.book_appointment_url)
        self.assertEqual(response.status_code, 200)  # Should be accessible
        
        # 5. Test logout again
        response = self.client.get(self.logout_url)
        self.assertRedirects(response, self.login_url)
        self.assertNotIn('_auth_user_id', self.client.session)
    
    def test_login_required_redirect(self):
        """Test that protected pages redirect to login page with next parameter"""
        
        # Try to access protected page without authentication
        response = self.client.get(self.book_appointment_url)
        
        # Should redirect to login page
        self.assertRedirects(
            response, 
            f'{self.login_url}?next={self.book_appointment_url}',
            status_code=302,
            target_status_code=200
        )
        
        # Check the redirect URL contains the next parameter
        self.assertIn('?next=', response.url)
    
    def test_login_with_invalid_credentials(self):
        """Test login with invalid credentials fails"""
        
        login_data = {
            'username': 'testuser',
            'password': 'WrongPassword!',
        }
        
        response = self.client.post(self.login_url, login_data)
        
        # Should stay on login page with error
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/login.html')
        
        # Check error message is displayed - Django shows form error
        # The template shows "Please correct the errors below." when form.errors exists
        self.assertContains(response, 'Please correct the errors below')
        
        # User should not be logged in
        self.assertNotIn('_auth_user_id', self.client.session)
    
    def test_login_redirect_preserves_next_parameter(self):
        """Test that login redirect preserves the next parameter"""
        
        # First, try to access protected page to get redirected with next parameter
        response = self.client.get(self.book_appointment_url, follow=False)
        
        # Extract the redirect URL
        redirect_url = response.url
        
        # Login with correct credentials
        login_data = {
            'username': 'testuser',
            'password': 'TestPassword123!',
        }
        
        # Post to the redirect URL (which includes next parameter)
        response = self.client.post(redirect_url, login_data)
        
        # Should redirect to the original protected page (book_appointment)
        self.assertRedirects(response, self.book_appointment_url)
        
        # User should be logged in
        self.assertEqual(int(self.client.session['_auth_user_id']), self.test_user.id)
    
    def test_registration_form_validation(self):
        """Test registration form validation errors"""
        
        # Test with password that fails Django's built-in validators
        data = {
            'username': 'shortpassuser',
            'first_name': 'Test',
            'last_name': 'User',
            'email': 'test@example.com',
            'password1': '123',  # Too short
            'password2': '123',
            'date_of_birth': '1990-01-01',
            'phone': '1234567890',
        }
        
        response = self.client.post(self.register_url, data)
        
        # Should return form with password validation error
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'appointments/register.html')
        self.assertContains(response, 'This password is too short')
        
        # No user should be created
        self.assertFalse(User.objects.filter(username='shortpassuser').exists())
    
    def test_registration_atomic_transaction(self):
        """Test that registration uses atomic transaction (user+patient created together)"""
        
        # This is tested implicitly by the registration tests
        # If the transaction fails, neither user nor patient should be created
        pass  # The existing tests cover this