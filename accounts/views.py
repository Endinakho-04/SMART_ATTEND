from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import authenticate, login
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.utils.dateparse import parse_date
from rest_framework.decorators import api_view
from rest_framework.response import Response
import csv
import json

from .models import *


# ---------------- AUTH / LOGIN ----------------
def role_based_login(request):
    if request.method == 'POST':
        username = request.POST['username']
        password = request.POST['password']

        user = authenticate(request, username=username, password=password)

        if user is not None:
            login(request, user)
            if user.is_superuser:
                return redirect('/admin/')

            if user.role == 'student':
                return redirect('student_dashboard')
            elif user.role == 'lecturer':
                return redirect('lecturer_dashboard')
            else:
                return redirect('home_login')
        else:
            messages.error(request, "Invalid username or password")

    return render(request, 'accounts/role_login.html')


# ---------------- STUDENT DASHBOARD ----------------
@login_required
def student_dashboard(request):
    run_closing_tasks()
    user = request.user

    try:
        student = Student.objects.get(user=user)
    except Student.DoesNotExist:
        return HttpResponse("No student profile found for this user.")

    enriched_courses = []

    for course in student.courses.all():
        attendance_records = Attendance.objects.filter(student=student, session__course=course)
        attended = attendance_records.filter(present=True).count()
        missed = attendance_records.filter(present=False).count()
        total = attended + missed
        percentage = round((attended / total) * 100) if total > 0 else 0

        sessions = course.sessions.all()

        enriched_courses.append({
            'course': course,
            'attended': attended,
            'missed': missed,
            'percentage': percentage,
            'sessions': sessions,
        })

    attendance_history = Attendance.objects.filter(student=student).order_by('-session__date')[:10]

    last_4 = Attendance.objects.filter(student=student).order_by('-session__date')[:4]
    absent_4_in_a_row = all(not r.present for r in last_4) and len(last_4) == 4

    return render(request, 'accounts/student_dashboard.html', {
        'student': student,
        'courses': enriched_courses,
        'attendance_history': attendance_history,
        'absent_4_in_a_row': absent_4_in_a_row,
    })


# ---------------- AUTO CLOSE SESSIONS ----------------
def close_session_and_mark_absent(session):
    if not session.end_time or not session.date:
        return  # skip sessions with missing data

    now = timezone.localtime()
    session_end_datetime = timezone.make_aware(
        timezone.datetime.combine(session.date, session.end_time)
    )

    if now >= session_end_datetime and session.is_active:
        students = session.course.students.all()
        for student in students:
            if not Attendance.objects.filter(student=student, session=session).exists():
                Attendance.objects.create(student=student, session=session, present=False)
        session.is_active = False
        session.save()



def run_closing_tasks():
    """Check all active sessions and close expired ones."""
    sessions = Session.objects.filter(is_active=True)
    for session in sessions:
        close_session_and_mark_absent(session)


# ---------------- COURSE DETAIL ----------------
@login_required
def course_detail(request, course_id):
    course = get_object_or_404(Course, id=course_id)

    if request.user.role == "lecturer":
        lecturer = get_object_or_404(Lecturer, user=request.user)

        if course.lecturer != lecturer:
            return HttpResponse("You are not the lecturer for this course.")

        attendance_records = Attendance.objects.filter(
            session__course=course
        ).select_related("student", "session")

        return render(request, "accounts/course_detail_lecturer.html", {
            "course": course,
            "attendance_records": attendance_records
        })

    elif request.user.role == "student":
        student = get_object_or_404(Student, user=request.user)

        attendance_records = Attendance.objects.filter(
            student=student, session__course=course
        ).select_related("session")

        return render(request, "accounts/course_detail_student.html", {
            "course": course,
            "attendance_records": attendance_records
        })

    return HttpResponse("Access denied.")


# ---------------- CSV DOWNLOAD ----------------
@login_required
def download_attendance_csv(request, course_id):
    course = get_object_or_404(Course, id=course_id)

    if request.user.role != "student":
        return HttpResponse("Access denied.")

    student = get_object_or_404(Student, user=request.user)

    attendance_records = Attendance.objects.filter(
        student=student, session__course=course
    ).select_related("session")

    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{course.name}_attendance.csv"'

    writer = csv.writer(response)
    writer.writerow(['Date', 'Start Time', 'Status'])

    for record in attendance_records:
        writer.writerow([
            record.session.date,
            record.session.start_time,
            "Present" if record.present else "Absent"
        ])

    return response


# ---------------- STUDENT NOTIFICATIONS ----------------
@login_required
def student_notifications(request):
    student = get_object_or_404(Student, user=request.user)
    courses = Course.objects.filter(students=student)

    course_alerts = []

    for course in courses:
        last_4 = Attendance.objects.filter(student=student, session__course=course).order_by('-session__date')[:4]
        if len(last_4) == 4:
            absent_4_in_a_row = all(not record.present for record in last_4)
            course_alerts.append({
                "course": course,
                "absent_4_in_a_row": absent_4_in_a_row,
                "attendance_records": last_4,
            })

    return render(request, "accounts/student_notifications.html", {
        "course_alerts": course_alerts,
    })


# ---------------- RFID API ----------------
@api_view(['POST'])
def mark_attendance(request):
    """
    Marks attendance when an RFID card is scanned.
    Handles missing students, courses, or sessions gracefully.
    """
    student_id = request.data.get('student_id')
    course_code = request.data.get('course_code')

    if not student_id or not course_code:
        return Response({
            "status": "failed",
            "error": "Missing student_id or course_code"
        }, status=400)

    try:
        student = Student.objects.get(user__student_number=student_id)
    except Student.DoesNotExist:
        # Log unknown UID
        RFIDLog.objects.create(uid=student_id, time=timezone.now())
        return Response({
            "status": "failed",
            "error": f"Student {student_id} not found"
        }, status=404)

    try:
        course = Course.objects.get(code=course_code)
    except Course.DoesNotExist:
        return Response({
            "status": "failed",
            "error": f"Course {course_code} not found"
        }, status=404)

    # Check if student is enrolled
    if course not in student.courses.all():
        return Response({
            "status": "failed",
            "error": f"Student {student_id} not enrolled in {course_code}"
        }, status=403)

    # Get the latest active session
    session = Session.objects.filter(course=course, is_active=True).last()
    if not session:
        return Response({
            "status": "failed",
            "error": f"No active session for course {course_code}"
        }, status=400)

    # Prevent duplicate attendance
    attendance, created = Attendance.objects.get_or_create(
        student=student,
        session=session,
        defaults={'present': True}
    )

    if not created:
        return Response({
            "status": "failed",
            "error": f"Attendance already marked for {student.user.username}"
        }, status=409)

    # Log RFID scan
    RFIDLog.objects.create(uid=student_id, time=timezone.now())

    return Response({
        "status": "success",
        "student": student.user.username,
        "session_id": session.id,
        "course": course.code
    })


# ---------------- LECTURER DASHBOARD ----------------
@login_required
def lecturer_dashboard(request):
    lecturer = get_object_or_404(Lecturer, user=request.user)
    courses = Course.objects.filter(lecturer=lecturer)

    if request.method == 'POST' and 'course_id' in request.POST:
        course_id = request.POST.get('course_id')
        date = request.POST.get('date')
        start_time = request.POST.get('start_time')
        end_time = request.POST.get('end_time')

        try:
            course = Course.objects.get(id=course_id, lecturer=lecturer)
            Session.objects.create(
                course=course,
                date=date,
                start_time=start_time,
                end_time=end_time,
                is_active=True
            )
            messages.success(request, f"Session created for {course.name} on {date}")
            return redirect('lecturer_dashboard')
        except Course.DoesNotExist:
            messages.error(request, "Invalid course selected.")

    elif request.method == 'POST' and 'end_session' in request.POST:
        session_id = request.POST.get('session_id')
        try:
            session = Session.objects.get(id=session_id, course__lecturer=lecturer)
            close_session_and_mark_absent(session)  # ✅ Ensure absentees marked
            messages.success(request, "Session ended successfully.")
            return redirect('lecturer_dashboard')
        except Session.DoesNotExist:
            messages.error(request, "Session not found.")

    sessions = Session.objects.filter(course__lecturer=lecturer, is_active=True)

    summary = []
    for course in courses:
        students = course.students.all()
        student_data = []
        for student in students:
            total = Attendance.objects.filter(student=student, session__course=course).count()
            present = Attendance.objects.filter(student=student, session__course=course, present=True).count()
            percentage = (present / total * 100) if total > 0 else 0
            student_data.append({
                'student': student,
                'total': total,
                'present': present,
                'percentage': round(percentage, 2)
            })
        summary.append({'course': course, 'students': student_data})

    return render(request, 'accounts/lecturer_dashboard.html', {
        'lecturer': lecturer,
        'courses': courses,
        'summary': summary,
        'sessions': sessions
    })


# ---------------- REPORTS ----------------
def reports_view(request):
    lecturer = getattr(request.user, 'lecturer', None)
    courses = Course.objects.filter(lecturer=lecturer) if lecturer else Course.objects.none()

    report_data = []
    course_id = request.GET.get("course")
    start_date = request.GET.get("start_date")
    end_date = request.GET.get("end_date")

    selected_course = None

    if course_id and lecturer:
        selected_course = Course.objects.get(id=course_id, lecturer=lecturer)

        sessions = Session.objects.filter(course=selected_course)
        if start_date:
            sessions = sessions.filter(date__gte=parse_date(start_date))
        if end_date:
            sessions = sessions.filter(date__lte=parse_date(end_date))

        total_records = Attendance.objects.filter(session__in=sessions).count()
        attended_count = Attendance.objects.filter(session__in=sessions, present=True).count()
        missed_count = Attendance.objects.filter(session__in=sessions, present=False).count()

        percentage = round((attended_count / total_records) * 100, 2) if total_records > 0 else 0

        report_data.append({
            "course": selected_course,
            "attended": attended_count,
            "missed": missed_count,
            "total_records": total_records,
            "percentage": percentage,
        })

    context = {
        "courses": courses,
        "report_data": report_data,
        "selected_course": selected_course,
        "start_date": start_date,
        "end_date": end_date,
    }
    return render(request, 'accounts/reports.html', context)


# ---------------- SIMPLE API FOR TESTING ----------------
@csrf_exempt
def attendance_api(request):
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            card_uid = data.get('uid')
            student_name = data.get('name')
            student_id = data.get('student_id')
            status = data.get('status')

            print(f"Attendance received: {student_name} ({student_id}) - {card_uid}")

            return JsonResponse({
                'status': 'success',
                'message': f'Attendance recorded for {student_name}',
                'timestamp': timezone.now().isoformat()
            })
        except json.JSONDecodeError:
            return JsonResponse({'status': 'error', 'message': 'Invalid JSON'}, status=400)

    return JsonResponse({'status': 'error', 'message': 'Method not allowed'}, status=405)
