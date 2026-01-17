from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from django.conf import settings

class CustomUser(AbstractUser):
    ROLE_CHOICES=[
        
        ('lecturer','Lecturer'),
        ('student','Student'), 
    ]
    role=models.CharField(max_length=20, choices=ROLE_CHOICES)
    student_number = models.CharField(max_length=20, blank=True, null=True) 

    
    def __str__(self):
        return f"{self.username} ({self.role})"
    
class Lecturer(models.Model):
      user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
      

class Course(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20)
    lecturer = models.ForeignKey(Lecturer, on_delete=models.CASCADE)

class Student(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    courses = models.ManyToManyField(Course,related_name="students")
class Session(models.Model):
    course = models.ForeignKey(Course, related_name="sessions", on_delete=models.CASCADE)
    date = models.DateField()
    start_time = models.TimeField(null=True, blank=True)   # allow empty
    end_time = models.TimeField(null=True, blank=True)     # allow empty
    is_active = models.BooleanField(default=True)

    def has_ended(self):
        from django.utils import timezone
        now = timezone.localtime()
        return now.date() > self.date or (now.date() == self.date and now.time() > self.end_time)

class Attendance(models.Model):
    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    present = models.BooleanField(default=True)
class RFIDLog(models.Model):
    uid = models.CharField(max_length=50)
    time = models.DateTimeField()