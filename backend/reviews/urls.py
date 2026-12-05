from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CourseViewSet, ProfessorViewSet, ReviewCreateView, ReviewReportView, SemesterListView, SiteInfoView

router = DefaultRouter()
router.register("professors", ProfessorViewSet, basename="professor")
router.register("courses", CourseViewSet, basename="course")

urlpatterns = [
    path("reviews/", ReviewCreateView.as_view(), name="review-create"),
    path("reviews/<int:pk>/report/", ReviewReportView.as_view(), name="review-report"),
    path("semesters/", SemesterListView.as_view(), name="semester-list"),
    path("site-info/", SiteInfoView.as_view(), name="site-info"),
    *router.urls,
]
