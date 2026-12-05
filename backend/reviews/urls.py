from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import CourseViewSet, ProfessorViewSet, ReviewCreateView

router = DefaultRouter()
router.register("professors", ProfessorViewSet, basename="professor")
router.register("courses", CourseViewSet, basename="course")

urlpatterns = [
    path("reviews/", ReviewCreateView.as_view(), name="review-create"),
    *router.urls,
]
