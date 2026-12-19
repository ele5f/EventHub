from django.contrib.auth import get_user_model
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class EmailAuthTests(APITestCase):
    def test_user_has_no_username_and_uses_email(self):
        user = User.objects.create_user(email="Jane@Example.com", password="Str0ng!pass")
        self.assertEqual(User.USERNAME_FIELD, "email")
        self.assertEqual(user.email, "jane@example.com")
        self.assertFalse(hasattr(user, "username"))

    def test_superuser(self):
        admin = User.objects.create_superuser(email="a@b.com", password="Str0ng!pass")
        self.assertTrue(admin.is_staff and admin.is_superuser)

    def test_register_201_and_duplicate_400(self):
        payload = {"email": "new@eventhub.com", "password": "Str0ng!pass123"}
        r = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertIn("token", r.data)
        r = self.client.post("/api/auth/register/", payload, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_login_with_email(self):
        User.objects.create_user(email="login@eventhub.com", password="Str0ng!pass123")
        r = self.client.post("/api/auth/login/",
                             {"email": "login@eventhub.com", "password": "Str0ng!pass123"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertIn("token", r.data)
        r = self.client.post("/api/auth/login/",
                             {"email": "login@eventhub.com", "password": "wrong"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
