from io import StringIO

from django.contrib.admin.sites import AdminSite
from django.contrib.auth import get_user_model
from django.core.management import call_command
from datetime import date

from django.test import SimpleTestCase, TestCase, override_settings
from rest_framework.test import APITestCase

from .admin import ReportAdmin, ReviewAdmin
from .models import Course, Professor, Report, Review, ReviewReply, ReviewVote
from .moderation import find_banned_words
from .schools import load_courses, load_schools, school_name
from .semesters import recent_semesters, semester_sort_key

User = get_user_model()
OMIT = object()  # leaves a field out of the request


class ReviewApiTests(APITestCase):
    def setUp(self):
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.other_professor = Professor.objects.create(full_name="Another Lecturer", faculty="BS")
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.other_course = Course.objects.create(code="INFT3108", title="IT Project Management")
        self.student = User.objects.create_user(email="student@kbtu.kz", password="Str0ng-pass-123", is_active=True)

    def post_review(self, **overrides):
        payload = {
            "professor": self.professor.id, "course": self.course.id, "rating": 5, "comment": "Clear lectures.",
            "clarity": 5, "workload": 3, "difficulty": 4, "grading_fairness": 4, "usefulness": 5,
            "semester": recent_semesters()[0],
        }
        payload.update(overrides)
        payload = {key: value for key, value in payload.items() if value is not OMIT}
        self.client.force_authenticate(self.student)
        return self.client.post("/api/reviews/", payload, format="json")

    def approve_all(self):
        Review.objects.update(status=Review.Status.APPROVED)

    def test_anonymous_user_cannot_post_review(self):
        response = self.client.post(
            "/api/reviews/", {"professor": self.professor.id, "course": self.course.id, "rating": 5}, format="json"
        )
        self.assertEqual(response.status_code, 401)

    def test_new_review_starts_as_pending_and_is_hidden(self):
        response = self.post_review()
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], Review.Status.PENDING)

        reviews = self.client.get(f"/api/professors/{self.professor.id}/reviews/")
        self.assertEqual(reviews.data["count"], 0)

    def test_approved_review_is_shown_and_counted(self):
        self.post_review(rating=4)
        self.approve_all()

        reviews = self.client.get(f"/api/professors/{self.professor.id}/reviews/")
        self.assertEqual(reviews.data["count"], 1)
        self.assertNotIn("user", reviews.data["results"][0])  # anonymous

        detail = self.client.get(f"/api/professors/{self.professor.id}/")
        self.assertEqual(detail.data["average_rating"], 4.0)
        self.assertEqual(detail.data["review_count"], 1)
        self.assertEqual(detail.data["rating_distribution"]["4"], 1)

    def test_pending_reviews_do_not_change_the_average(self):
        self.post_review(rating=1)
        response = self.client.get(f"/api/professors/{self.professor.id}/")
        self.assertIsNone(response.data["average_rating"])
        self.assertEqual(response.data["review_count"], 0)

    def test_rating_must_be_between_1_and_5(self):
        self.assertEqual(self.post_review(rating=0).status_code, 400)
        self.assertEqual(self.post_review(rating=6).status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_comment_is_limited_to_500_characters(self):
        self.assertEqual(self.post_review(comment="a" * 501).status_code, 400)

    def test_one_review_per_user_per_professor_per_course(self):
        self.assertEqual(self.post_review().status_code, 201)
        self.assertEqual(self.post_review(comment="Again").status_code, 400)
        # Same professor, different course is allowed
        self.assertEqual(self.post_review(course=self.other_course.id).status_code, 201)
        self.assertEqual(Review.objects.count(), 2)

    def test_search_and_faculty_filter(self):
        self.assertEqual(self.client.get("/api/professors/", {"search": "test"}).data["count"], 1)
        self.assertEqual(self.client.get("/api/professors/", {"faculty": "bs"}).data["count"], 1)
        # Schools come in the order the KBTU site lists them, with their full names
        self.assertEqual(
            self.client.get("/api/professors/faculties/").data,
            [
                {"code": "SITE", "name": "School of Information Technology and Engineering"},
                {"code": "BS", "name": "Business School"},
            ],
        )

    def test_professor_has_school_name(self):
        item = self.client.get("/api/professors/", {"faculty": "SITE"}).data["results"][0]
        self.assertEqual(item["faculty"], "SITE")
        self.assertEqual(item["faculty_name"], "School of Information Technology and Engineering")
        detail = self.client.get(f"/api/professors/{self.other_professor.id}/").data
        self.assertEqual(detail["faculty_name"], "Business School")

    def test_courses_list(self):
        response = self.client.get("/api/courses/")
        self.assertEqual([course["code"] for course in response.data], ["CSCI2208", "INFT3108"])

    def test_admin_approve_action(self):
        self.post_review()
        admin = ReviewAdmin(Review, AdminSite())
        admin.message_user = lambda *args, **kwargs: None
        admin.approve(request=None, queryset=Review.objects.all())
        self.assertEqual(Review.objects.get().status, Review.Status.APPROVED)


class SchoolDataTests(SimpleTestCase):
    """The staff file copied from kbtu.edu.kz must stay clean when someone edits it by hand."""

    def test_eleven_schools_with_unique_codes(self):
        codes = [school["code"] for school in load_schools()]
        self.assertEqual(len(codes), 11)
        self.assertEqual(len(set(codes)), 11)
        for school in load_schools():
            self.assertTrue(school["name"] and school["name_ru"] and school["source"].startswith("https://kbtu.edu.kz/"))
            self.assertTrue(school["source_en"].startswith("https://kbtu.edu.kz/en/"))
            self.assertTrue(school["professors"], f"{school['code']} has no professors")

    def test_every_professor_is_listed_once(self):
        people = [person for school in load_schools() for person in school["professors"]]
        for key in ["name", "name_ru"]:
            names = [person[key] for person in people]
            self.assertEqual(len(names), len(set(names)), key)
            for name in names:
                self.assertEqual(name, " ".join(name.split()), f"extra spaces in {name!r}")
                self.assertLessEqual(len(name), Professor._meta.get_field("full_name").max_length)

    def test_names_are_in_english(self):
        for school in load_schools():
            for person in school["professors"]:
                self.assertRegex(person["name"], r"^[A-Za-z][A-Za-z .'-]+$", person["name_ru"])

    def test_unknown_code_falls_back_to_the_code(self):
        self.assertEqual(school_name("SITE"), "School of Information Technology and Engineering")
        self.assertEqual(school_name("XYZ"), "XYZ")


class SeedDemoTests(TestCase):
    def seed(self):
        call_command("seed_demo", stdout=StringIO())

    def test_loads_real_staff_and_no_reviews(self):
        self.seed()
        expected = sum(len(school["professors"]) for school in load_schools())
        self.assertEqual(Professor.objects.count(), expected)
        self.assertEqual(Professor.objects.values("faculty").distinct().count(), 11)
        self.assertTrue(Professor.objects.filter(full_name="Shamoi Pakizar", faculty="SITE").exists())
        self.assertFalse(Professor.objects.filter(full_name__regex=r"[А-Яа-яЁёӘәҒғҚқҢңӨөҰұҮүІі]").exists())
        # Ratings of real people must come from real students, so the command writes no reviews
        self.assertEqual(Review.objects.count(), 0)

    @override_settings(DEBUG=True)
    def test_demo_accounts_only_while_developing(self):
        self.seed()
        self.assertTrue(User.objects.filter(email="moderator@kbtu.kz", is_staff=True, is_active=True).exists())
        self.assertEqual(User.objects.filter(email__startswith="student").count(), 5)

    def test_no_demo_accounts_on_the_public_site_and_old_ones_are_switched_off(self):
        # Tests run with DEBUG=False, like the live site
        User.objects.create_user(email="student1@kbtu.kz", password="student-demo-2026", is_active=True)
        self.seed()
        self.assertFalse(User.objects.filter(email="moderator@kbtu.kz").exists())
        self.assertFalse(User.objects.get(email="student1@kbtu.kz").is_active)

    @override_settings(DEBUG=True)
    def test_demo_accounts_can_be_skipped(self):
        call_command("seed_demo", "--no-demo-accounts", stdout=StringIO())
        self.assertFalse(User.objects.filter(email="moderator@kbtu.kz").exists())

    def test_running_twice_changes_nothing(self):
        self.seed()
        count = Professor.objects.count()
        self.seed()
        self.assertEqual(Professor.objects.count(), count)

    def test_removes_old_fictional_professors_and_their_reviews(self):
        fake = Professor.objects.create(full_name="Daniyar Akhmetov", faculty="SITE")
        fake_female = Professor.objects.create(full_name="Aigerim Bekova", faculty="BS")
        course = Course.objects.create(code="INFT3108", title="IT Project Management")
        student = User.objects.create_user(email="student9@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        Review.objects.create(user=student, professor=fake, course=course, rating=5)
        Review.objects.create(user=student, professor=fake_female, course=course, rating=2)
        self.seed()
        self.assertFalse(Professor.objects.filter(pk__in=[fake.pk, fake_female.pk]).exists())
        self.assertEqual(Review.objects.count(), 0)

    def test_renames_russian_names_and_keeps_reviews_and_account(self):
        account = User.objects.create_user(email="p.shamoi@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        old = Professor.objects.create(full_name="Шамои Пакизар Сулгадиновна", faculty="SITE", account=account)
        course = Course.objects.create(code="CSCI2104", title="Databases")
        student = User.objects.create_user(email="student8@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        Review.objects.create(user=student, professor=old, course=course, rating=5)
        out = StringIO()
        call_command("seed_demo", stdout=out)
        old.refresh_from_db()
        self.assertEqual((old.full_name, old.account), ("Shamoi Pakizar", account))
        self.assertEqual(old.reviews.count(), 1)
        self.assertFalse(Professor.objects.filter(full_name="Шамои Пакизар Сулгадиновна").exists())
        self.assertEqual(Professor.objects.filter(full_name="Shamoi Pakizar").count(), 1)
        self.assertIn("1 renamed to English", out.getvalue())

    def test_keeps_professors_added_by_hand(self):
        kept = Professor.objects.create(full_name="Added In Admin", faculty="SITE")
        self.seed()
        self.assertTrue(Professor.objects.filter(pk=kept.pk).exists())


class CourseApiTests(APITestCase):
    def setUp(self):
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.other_course = Course.objects.create(code="INFT3108", title="IT Project Management")
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.other_professor = Professor.objects.create(full_name="Another Lecturer", faculty="BS")
        self.students = [
            User.objects.create_user(email=f"s{n}@kbtu.kz", password="Str0ng-pass-123", is_active=True) for n in range(3)
        ]

    def review(self, student, professor, rating, status=Review.Status.APPROVED, course=None):
        return Review.objects.create(
            user=student, professor=professor, course=course or self.course, rating=rating, status=status
        )

    def test_list_is_not_paged_and_searches_code_and_title(self):
        self.assertEqual(len(self.client.get("/api/courses/").data), 2)
        by_code = self.client.get("/api/courses/", {"search": "inft"}).data
        self.assertEqual([course["code"] for course in by_code], ["INFT3108"])
        by_title = self.client.get("/api/courses/", {"search": "software"}).data
        self.assertEqual([course["code"] for course in by_title], ["CSCI2208"])

    def test_list_has_scores_from_approved_reviews_only(self):
        self.review(self.students[0], self.professor, 4)
        self.review(self.students[1], self.professor, 1, status=Review.Status.PENDING)
        course = self.client.get("/api/courses/", {"search": "CSCI"}).data[0]
        self.assertEqual(course["average_rating"], 4.0)
        self.assertEqual(course["review_count"], 1)

    def test_order_by_rating(self):
        self.review(self.students[0], self.professor, 2)
        self.review(self.students[0], self.professor, 5, course=self.other_course)
        codes = [course["code"] for course in self.client.get("/api/courses/", {"ordering": "rating"}).data]
        self.assertEqual(codes, ["INFT3108", "CSCI2208"])

    def test_detail_lists_professors_rated_for_the_course(self):
        self.review(self.students[0], self.professor, 5)
        self.review(self.students[1], self.professor, 3)
        self.review(self.students[2], self.other_professor, 2)
        self.review(self.students[2], self.professor, 1, status=Review.Status.REJECTED, course=self.other_course)
        data = self.client.get(f"/api/courses/{self.course.id}/").data
        self.assertEqual(data["review_count"], 3)
        self.assertEqual(data["rating_distribution"]["5"], 1)
        self.assertEqual(
            [(row["full_name"], row["average_rating"], row["review_count"]) for row in data["professors"]],
            [("Test Professor", 4.0, 2), ("Another Lecturer", 2.0, 1)],
        )

    def test_course_reviews_show_the_professor_but_not_the_author(self):
        self.review(self.students[0], self.professor, 5)
        self.review(self.students[1], self.other_professor, 4, status=Review.Status.PENDING)
        data = self.client.get(f"/api/courses/{self.course.id}/reviews/").data
        self.assertEqual(data["count"], 1)
        review = data["results"][0]
        self.assertEqual(review["professor"], {"id": self.professor.id, "full_name": "Test Professor"})
        self.assertNotIn("user", review)

    def test_unknown_course_is_404(self):
        self.assertEqual(self.client.get("/api/courses/999/").status_code, 404)



class CriteriaTests(APITestCase):
    def setUp(self):
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.students = [
            User.objects.create_user(email=f"c{n}@kbtu.kz", password="Str0ng-pass-123", is_active=True) for n in range(3)
        ]

    def post(self, student, **scores):
        payload = {"professor": self.professor.id, "course": self.course.id, "rating": 4, "semester": recent_semesters()[0],
                   "clarity": 4, "workload": 3, "difficulty": 3, "grading_fairness": 4, "usefulness": 5}
        payload.update(scores)
        self.client.force_authenticate(student)
        return self.client.post("/api/reviews/", payload, format="json")

    def test_all_five_criteria_are_required(self):
        for field in ["clarity", "workload", "difficulty", "grading_fairness", "usefulness"]:
            self.client.force_authenticate(self.students[0])
            payload = {"professor": self.professor.id, "course": self.course.id, "rating": 4, "semester": recent_semesters()[0],
                       "clarity": 4, "workload": 3, "difficulty": 3, "grading_fairness": 4, "usefulness": 5}
            del payload[field]
            response = self.client.post("/api/reviews/", payload, format="json")
            self.assertEqual(response.status_code, 400, field)
            self.assertIn(field, response.data)
        self.assertEqual(self.post(self.students[0], clarity=None).status_code, 400)
        self.assertFalse(Review.objects.exists())

    def test_criteria_must_be_between_1_and_5(self):
        self.assertEqual(self.post(self.students[0], workload=0).status_code, 400)
        self.assertEqual(self.post(self.students[0], usefulness=6).status_code, 400)

    def test_averages_per_criterion_on_professor_and_course(self):
        self.post(self.students[0], clarity=5, workload=2)
        self.post(self.students[1], clarity=2, workload=5)
        # A review from before the criteria existed has no scores and must not break the averages
        Review.objects.create(user=self.students[2], professor=self.professor, course=self.course, rating=3)
        Review.objects.update(status=Review.Status.APPROVED)

        for url in [f"/api/professors/{self.professor.id}/", f"/api/courses/{self.course.id}/"]:
            averages = self.client.get(url).data["criteria_averages"]
            self.assertEqual(averages["clarity"], 3.5)
            self.assertEqual(averages["workload"], 3.5)
            self.assertEqual(averages["usefulness"], 5.0)

    def test_each_review_shows_its_scores(self):
        self.post(self.students[0], clarity=5)
        Review.objects.create(user=self.students[1], professor=self.professor, course=self.course, rating=3)
        Review.objects.update(status=Review.Status.APPROVED)
        results = self.client.get(f"/api/professors/{self.professor.id}/reviews/").data["results"]
        by_rating = {review["rating"]: review["criteria"] for review in results}
        self.assertEqual(by_rating[4]["clarity"], 5)
        self.assertIsNone(by_rating[3])

    def test_no_reviews_means_no_averages(self):
        averages = self.client.get(f"/api/professors/{self.professor.id}/").data["criteria_averages"]
        self.assertEqual(set(averages.values()), {None})



class SemesterListTests(SimpleTestCase):
    def test_current_semester_first_then_older(self):
        self.assertEqual(recent_semesters(date(2026, 12, 5), 4), ["Fall 2026", "Summer 2026", "Spring 2026", "Fall 2025"])
        self.assertEqual(recent_semesters(date(2027, 2, 1), 2), ["Spring 2027", "Fall 2026"])
        self.assertEqual(recent_semesters(date(2026, 6, 15), 2), ["Summer 2026", "Spring 2026"])
        self.assertEqual(len(recent_semesters()), 12)

    def test_sort_key_orders_newest_first(self):
        values = ["Spring 2026", "", "Fall 2025", "Fall 2026"]
        self.assertEqual(sorted(values, key=semester_sort_key, reverse=True), ["Fall 2026", "Spring 2026", "Fall 2025", ""])


class SemesterTests(APITestCase):
    def setUp(self):
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.other_professor = Professor.objects.create(full_name="Another Lecturer", faculty="SITE")
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.student = User.objects.create_user(email="sem@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        self.this, self.last = recent_semesters()[0], recent_semesters()[1]

    def post(self, semester, professor=None):
        self.client.force_authenticate(self.student)
        return self.client.post("/api/reviews/", {
            "professor": (professor or self.professor).id, "course": self.course.id, "semester": semester, "rating": 4,
            "clarity": 4, "workload": 3, "difficulty": 3, "grading_fairness": 4, "usefulness": 5,
        }, format="json")

    def test_semester_is_required_and_must_be_from_the_list(self):
        self.assertEqual(self.post("").status_code, 400)
        self.assertEqual(self.post("Winter 2026").status_code, 400)
        self.assertEqual(self.post("Fall 2009").status_code, 400)
        self.assertEqual(self.client.get("/api/semesters/").data, recent_semesters())

    def test_one_review_per_course_per_semester(self):
        self.assertEqual(self.post(self.this).status_code, 201)
        again = self.post(self.this)
        self.assertEqual(again.status_code, 400)
        self.assertIn(self.this, again.data["non_field_errors"][0])
        # A retake in another semester can be rated again
        self.assertEqual(self.post(self.last).status_code, 201)

    def test_review_shows_its_semester_and_can_be_filtered(self):
        self.post(self.this)
        self.post(self.last)
        self.post(self.last, professor=self.other_professor)
        Review.objects.update(status=Review.Status.APPROVED)
        url = f"/api/professors/{self.professor.id}/reviews/"
        self.assertEqual(self.client.get(url).data["count"], 2)
        filtered = self.client.get(url, {"semester": self.last}).data
        self.assertEqual([review["semester"] for review in filtered["results"]], [self.last])
        # The course page filters the same way
        course_reviews = self.client.get(f"/api/courses/{self.course.id}/reviews/", {"semester": self.last}).data
        self.assertEqual(course_reviews["count"], 2)

    def test_lists_filtered_by_semester_count_only_that_semester(self):
        self.post(self.this)
        self.post(self.last, professor=self.other_professor)
        Review.objects.update(status=Review.Status.APPROVED)
        names = [p["full_name"] for p in self.client.get("/api/professors/", {"semester": self.this}).data["results"]]
        self.assertEqual(names, ["Test Professor"])
        courses = self.client.get("/api/courses/", {"semester": self.this}).data
        self.assertEqual(courses[0]["review_count"], 1)
        # A detail page still opens with a semester that has no reviews
        self.assertEqual(self.client.get(f"/api/professors/{self.other_professor.id}/reviews/", {"semester": self.this}).status_code, 200)



@override_settings(REVIEW_REPORTS_TO_HIDE=2)
class ReportTests(APITestCase):
    def setUp(self):
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.author, self.reader, self.other_reader = [
            User.objects.create_user(email=f"r{n}@kbtu.kz", password="Str0ng-pass-123", is_active=True) for n in range(3)
        ]
        self.review = Review.objects.create(
            user=self.author, professor=self.professor, course=self.course, rating=1,
            comment="Rude words here", status=Review.Status.APPROVED,
        )
        self.url = f"/api/reviews/{self.review.id}/report/"

    def report(self, user, reason="offensive", **extra):
        self.client.force_authenticate(user)
        return self.client.post(self.url, {"reason": reason, **extra}, format="json")

    def test_login_is_required(self):
        self.assertEqual(self.client.post(self.url, {"reason": "spam"}, format="json").status_code, 401)

    def test_report_is_saved_once_per_student(self):
        response = self.report(self.reader, comment="Insults the teacher")
        self.assertEqual(response.status_code, 201)
        report = Report.objects.get()
        self.assertEqual((report.user, report.reason, report.resolved), (self.reader, "offensive", False))
        self.assertEqual(self.report(self.reader).status_code, 400)
        self.assertEqual(Report.objects.count(), 1)

    def test_reason_must_be_from_the_list_and_comment_is_short(self):
        self.assertEqual(self.report(self.reader, reason="boring").status_code, 400)
        self.assertEqual(self.report(self.reader, comment="a" * 301).status_code, 400)

    def test_author_cannot_report_own_review(self):
        self.assertEqual(self.report(self.author).status_code, 400)

    def test_only_published_reviews_can_be_reported(self):
        Review.objects.update(status=Review.Status.PENDING)
        self.assertEqual(self.report(self.reader).status_code, 404)

    def test_enough_reports_hide_the_review_until_a_moderator_decides(self):
        self.report(self.reader)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.APPROVED)  # one report: still visible
        self.report(self.other_reader)
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.PENDING)
        self.assertTrue(self.review.hidden_by_reports)
        self.assertEqual(self.client.get(f"/api/professors/{self.professor.id}/reviews/").data["count"], 0)

    def test_reader_sees_what_they_reported_and_which_review_is_theirs(self):
        self.report(self.reader)
        url = f"/api/professors/{self.professor.id}/reviews/"
        self.client.force_authenticate(self.reader)
        review = self.client.get(url).data["results"][0]
        self.assertEqual((review["reported_by_me"], review["is_mine"]), (True, False))
        self.client.force_authenticate(self.author)
        review = self.client.get(url).data["results"][0]
        self.assertEqual((review["reported_by_me"], review["is_mine"]), (False, True))
        self.client.force_authenticate(None)
        review = self.client.get(url).data["results"][0]
        self.assertEqual((review["reported_by_me"], review["is_mine"]), (False, False))

    def admin_action(self, admin_class, model, action):
        admin = admin_class(model, AdminSite())
        admin.message_user = lambda *args, **kwargs: None
        getattr(admin, action)(request=None, queryset=model.objects.all())

    def test_moderator_keeps_a_hidden_review(self):
        self.report(self.reader)
        self.report(self.other_reader)
        self.admin_action(ReportAdmin, Report, "keep")
        self.review.refresh_from_db()
        self.assertEqual((self.review.status, self.review.hidden_by_reports), (Review.Status.APPROVED, False))
        self.assertFalse(Report.objects.filter(resolved=False).exists())

    def test_moderator_removes_a_reported_review(self):
        self.report(self.reader)
        self.admin_action(ReportAdmin, Report, "remove")
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.REJECTED)
        self.assertFalse(Report.objects.filter(resolved=False).exists())

    def test_review_admin_actions_close_reports_even_on_a_filtered_list(self):
        self.report(self.reader)
        self.report(self.other_reader)  # hidden: status is pending now
        admin = ReviewAdmin(Review, AdminSite())
        admin.message_user = lambda *args, **kwargs: None
        admin.approve(request=None, queryset=Review.objects.filter(status=Review.Status.PENDING))
        self.review.refresh_from_db()
        self.assertEqual(self.review.status, Review.Status.APPROVED)
        self.assertFalse(Report.objects.filter(resolved=False).exists())



class WordFilterTests(SimpleTestCase):
    def test_finds_word_starts_in_any_case(self):
        self.assertEqual(find_banned_words("Он ИДИОТ и дебилы вокруг"), ["идиот", "дебилы"])
        self.assertEqual(find_banned_words("What the FUCKING hell"), ["fucking"])
        self.assertEqual(find_banned_words("Ёбаный курс, ебаный стыд"), ["ебаный"])  # ё counts as е

    def test_ordinary_words_pass(self):
        for text in ["Clear lectures, fair grading.", "Assessment in Scunthorpe", "Сложный курс, но полезный",
                     "Оқытушы өте жақсы түсіндіреді", "", None]:
            self.assertEqual(find_banned_words(text), [], text)

    def test_repeats_are_listed_once(self):
        self.assertEqual(find_banned_words("shit shit SHIT"), ["shit"])


class ApprovalModeTests(APITestCase):
    def setUp(self):
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE")
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.student = User.objects.create_user(email="w@kbtu.kz", password="Str0ng-pass-123", is_active=True)

    def post(self, comment, semester_index=0):
        self.client.force_authenticate(self.student)
        return self.client.post("/api/reviews/", {
            "professor": self.professor.id, "course": self.course.id, "semester": recent_semesters()[semester_index],
            "rating": 4, "clarity": 4, "workload": 3, "difficulty": 3, "grading_fairness": 4, "usefulness": 5,
            "comment": comment,
        }, format="json")

    def test_by_default_every_review_waits(self):
        response = self.post("Great course")
        self.assertEqual(response.data["status"], "pending")
        self.assertIn("after a moderator approves", response.data["detail"])
        self.assertTrue(self.client.get("/api/site-info/").data["reviews_require_approval"])

    @override_settings(REVIEWS_REQUIRE_APPROVAL=False)
    def test_clean_review_is_published_at_once(self):
        response = self.post("Great course")
        self.assertEqual(response.data["status"], "approved")
        self.assertEqual(response.data["detail"], "Thanks! Your review is published.")
        self.assertEqual(self.client.get(f"/api/professors/{self.professor.id}/reviews/").data["count"], 1)
        self.assertFalse(self.client.get("/api/site-info/").data["reviews_require_approval"])

    @override_settings(REVIEWS_REQUIRE_APPROVAL=False)
    def test_review_with_banned_words_waits_and_shows_the_words_to_moderators(self):
        response = self.post("Преподаватель идиот")
        self.assertEqual(response.data["status"], "pending")
        self.assertIn("words the site does not allow", response.data["detail"])
        self.assertEqual(Review.objects.get().flagged_words, "идиот")
        self.assertEqual(self.client.get(f"/api/professors/{self.professor.id}/reviews/").data["count"], 0)



class ReplyAndHelpfulTests(APITestCase):
    def setUp(self):
        make = lambda email: User.objects.create_user(email=email, password="Str0ng-pass-123", is_active=True)
        self.author, self.reader, self.teacher, self.other_teacher = (
            make("author@kbtu.kz"), make("reader@kbtu.kz"), make("teacher@kbtu.kz"), make("other.teacher@kbtu.kz")
        )
        self.professor = Professor.objects.create(full_name="Test Professor", faculty="SITE", account=self.teacher)
        Professor.objects.create(full_name="Someone Else", faculty="SITE", account=self.other_teacher)
        self.course = Course.objects.create(code="CSCI2208", title="Software Engineering")
        self.review = Review.objects.create(
            user=self.author, professor=self.professor, course=self.course, rating=2,
            comment="Too fast.", status=Review.Status.APPROVED,
        )
        self.reviews_url = f"/api/professors/{self.professor.id}/reviews/"

    def reply(self, user, text="Thanks, I will slow down."):
        self.client.force_authenticate(user)
        return self.client.post(f"/api/reviews/{self.review.id}/reply/", {"text": text}, format="json")

    def test_professor_replies_once_and_everyone_sees_it(self):
        self.assertEqual(self.reply(self.teacher).status_code, 201)
        self.assertEqual(self.reply(self.teacher, "Again").status_code, 400)
        self.client.force_authenticate(None)
        review = self.client.get(self.reviews_url).data["results"][0]
        self.assertEqual(review["reply"]["text"], "Thanks, I will slow down.")

    def test_only_the_linked_professor_can_reply(self):
        self.assertEqual(self.reply(self.reader).status_code, 403)
        self.assertEqual(self.reply(self.other_teacher).status_code, 403)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/reviews/{self.review.id}/reply/", {"text": "Hi"}).status_code, 401)
        self.assertFalse(ReviewReply.objects.exists())

    def test_reply_must_be_polite_and_not_empty(self):
        self.assertEqual(self.reply(self.teacher, "   ").status_code, 400)
        response = self.reply(self.teacher, "You are an idiot")
        self.assertEqual(response.status_code, 400)
        self.assertIn("idiot", response.data["text"][0])

    def test_me_says_which_professor_the_account_is(self):
        self.client.force_authenticate(self.teacher)
        self.assertEqual(self.client.get("/api/auth/me/").data["professor"], {"id": self.professor.id, "full_name": "Test Professor"})
        self.client.force_authenticate(self.reader)
        self.assertIsNone(self.client.get("/api/auth/me/").data["professor"])

    def vote(self, user, method="post"):
        self.client.force_authenticate(user)
        return getattr(self.client, method)(f"/api/reviews/{self.review.id}/helpful/")

    def test_helpful_votes_count_once_per_student_and_can_be_taken_back(self):
        self.assertEqual(self.vote(self.reader).data, {"helpful_count": 1, "voted_helpful": True})
        self.assertEqual(self.vote(self.reader).data["helpful_count"], 1)  # voting twice changes nothing
        self.assertEqual(self.vote(self.teacher).data["helpful_count"], 2)
        self.assertEqual(self.vote(self.reader, "delete").data, {"helpful_count": 1, "voted_helpful": False})
        self.assertEqual(ReviewVote.objects.count(), 1)

    def test_no_vote_for_your_own_review_and_login_needed(self):
        self.assertEqual(self.vote(self.author).status_code, 400)
        self.client.force_authenticate(None)
        self.assertEqual(self.client.post(f"/api/reviews/{self.review.id}/helpful/").status_code, 401)

    def test_most_helpful_reviews_come_first_unless_newest_is_asked(self):
        newer = Review.objects.create(
            user=self.reader, professor=self.professor, course=self.course, semester="Fall 2025", rating=5,
            comment="Newer", status=Review.Status.APPROVED,
        )
        self.vote(self.teacher)  # the older review gets a vote
        self.client.force_authenticate(self.teacher)
        results = self.client.get(self.reviews_url).data["results"]
        self.assertEqual([r["id"] for r in results], [self.review.id, newer.id])
        self.assertEqual((results[0]["helpful_count"], results[0]["voted_helpful"]), (1, True))
        newest = self.client.get(self.reviews_url, {"ordering": "newest"}).data["results"]
        self.assertEqual([r["id"] for r in newest], [newer.id, self.review.id])


class ReactAppTests(TestCase):
    """In production Django also serves the built React app."""

    def setUp(self):
        import tempfile
        from pathlib import Path

        self.dist = Path(tempfile.mkdtemp())
        (self.dist / "index.html").write_text("<div id=root></div>", encoding="utf-8")

    def test_app_pages_get_index_html_but_api_and_admin_keep_their_routes(self):
        with self.settings(FRONTEND_DIST=self.dist):
            for url in ["/professors/5", "/courses/2", "/login", "/verify?token=abc"]:
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200, url)
                self.assertIn(b"id=root", b"".join(response.streaming_content))
            self.assertEqual(self.client.get("/api/semesters/").status_code, 200)
            self.assertEqual(self.client.get("/api/nothing-here/").status_code, 404)
            self.assertEqual(self.client.get("/admin").status_code, 301)  # goes on to /admin/

    def test_without_a_build_the_app_pages_say_so(self):
        from pathlib import Path

        with self.settings(FRONTEND_DIST=Path("/nonexistent")):
            self.assertEqual(self.client.get("/professors/5").status_code, 404)



class CourseDataTests(SimpleTestCase):
    """The course list taken from the KBTU curricula must stay clean when someone edits it by hand."""

    def test_codes_are_unique_and_well_formed(self):
        import re

        codes = [course["code"] for course in load_courses()]
        self.assertGreaterEqual(len(codes), 300)
        self.assertEqual(len(codes), len(set(codes)))
        for code in codes:
            self.assertRegex(code, r"^[A-Z]{2,5}\d{3,4}(-[A-Z]{2,5}\d{3,4})?$")
            self.assertLessEqual(len(code), Course._meta.get_field("code").max_length)

    def test_every_course_has_a_title_and_known_schools(self):
        known = {school["code"] for school in load_schools()}
        for course in load_courses():
            self.assertTrue(course["title"].strip(), course["code"])
            # Titles are in English; a Kazakh or Russian title, or a Cyrillic letter inside an English word, is a copy error
            self.assertRegex(course["title"], r"^[\x20-\x7E]+$", course["code"])
            self.assertLessEqual(len(course["title"]), Course._meta.get_field("title").max_length)
            self.assertTrue(course["schools"], course["code"])
            self.assertLessEqual(set(course["schools"]), known, course["code"])


class CourseSeedTests(TestCase):
    def seed(self):
        call_command("seed_demo", stdout=StringIO())

    def test_loads_the_catalog_with_schools(self):
        self.seed()
        self.assertEqual(Course.objects.count(), len(load_courses()))
        databases = Course.objects.get(code="CSCI2104")
        self.assertEqual((databases.title, databases.schools), ("Databases", ["SITE"]))
        self.assertIn("SSS", Course.objects.get(code="HUM1101").schools)

    def test_fixes_old_titles_and_removes_made_up_courses_without_reviews(self):
        Course.objects.create(code="INFT3107", title="Fundamentals of Information Systems")
        Course.objects.create(code="MKT2301", title="Marketing")
        self.seed()
        self.assertEqual(Course.objects.get(code="INFT3107").title, "Basics of Information Systems")
        self.assertFalse(Course.objects.filter(code="MKT2301").exists())

    def test_keeps_a_made_up_course_that_has_reviews(self):
        course = Course.objects.create(code="FIN2201", title="Corporate Finance")
        professor = Professor.objects.create(full_name="Test Professor", faculty="BS")
        student = User.objects.create_user(email="seed@kbtu.kz", password="Str0ng-pass-123", is_active=True)
        Review.objects.create(user=student, professor=professor, course=course, rating=4)
        out = StringIO()
        call_command("seed_demo", stdout=out)
        self.assertTrue(Course.objects.filter(code="FIN2201").exists())
        self.assertIn("FIN2201", out.getvalue())


class CourseSchoolFilterTests(APITestCase):
    def setUp(self):
        Course.objects.create(code="CSCI2104", title="Databases", schools=["SITE"])
        Course.objects.create(code="FIN1205", title="Corporate Finance", schools=["BS"])
        Course.objects.create(code="HUM1101", title="History of Kazakhstan", schools=["SITE", "BS", "SSS"])

    def codes(self, **params):
        return [course["code"] for course in self.client.get("/api/courses/", params).data]

    def test_filter_by_school(self):
        self.assertEqual(self.codes(school="BS"), ["FIN1205", "HUM1101"])
        self.assertEqual(self.codes(school="site"), ["CSCI2104", "HUM1101"])
        self.assertEqual(self.codes(school="SL"), [])
        self.assertEqual(len(self.codes()), 3)

    def test_course_shows_its_schools(self):
        course = self.client.get("/api/courses/", {"search": "HUM"}).data[0]
        self.assertEqual(course["schools"], ["SITE", "BS", "SSS"])
        detail = self.client.get(f"/api/courses/{course['id']}/").data
        self.assertEqual(detail["school_names"][1], "Business School")
