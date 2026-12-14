from datetime import timedelta
from http import HTTPStatus
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from wagtail.models import Site
from wagtail.test.utils import WagtailPageTestCase

import requests
from django_recaptcha.client import RecaptchaResponse

from rca.enquire_to_study.factories import (
    EnquiryFormSubmissionFactory,
    EnquiryReasonFactory,
    StartDateFactory,
)
from rca.enquire_to_study.forms import EnquireToStudyForm
from rca.enquire_to_study.models import EnquireToStudySettings, EnquiryFormSubmission
from rca.enquire_to_study.views import EnquireToStudyFormView
from rca.enquire_to_study.wagtail_hooks import EnquiryFormSubmissionAdmin
from rca.programmes.factories import (
    DegreeLevelFactory,
    ProgrammePageFactory,
    ProgrammePageProgrammeTypeFactory,
    ProgrammeTypeFactory,
)
from rca.programmes.models import ProgrammePageDegreeLevel


def create_programme(title, qs_code):
    page = ProgrammePageFactory(title=title, qs_code=1)
    ProgrammePageProgrammeTypeFactory(page=page, programme_type=ProgrammeTypeFactory())
    return ProgrammePageDegreeLevel.objects.create(
        source_page=page,
        level=DegreeLevelFactory(title="MA"),
        qs_code=qs_code,
        credits="180",
        time="1 year",
    )


def get_form_data(*programmes):
    return {
        "first_name": "Monty",
        "last_name": "Python",
        "email": "montypython@holygrail.com",
        "phone_number": "+12125552368",
        "country_of_residence": "GB",
        "city": "Bristol",
        "country_of_citizenship": "GB",
        "programmes": [programme.pk for programme in programmes],
        "start_date": StartDateFactory(qs_code="jan-18").pk,
        "enquiry_reason": EnquiryReasonFactory(reason="Fees").pk,
        "enquiry_questions": "What is your name?",
        "is_read_data_protection_policy": True,
        "g-recaptcha-response": "PASSED",
    }


class EnquireToStudyFormViewTest(TestCase):
    def test_path_existed(self):
        response = self.client.get(reverse("enquire_to_study:enquire_to_study_form"))
        self.assertEqual(response.status_code, HTTPStatus.OK)

    def test_environment_set_in_context(self):
        request = RequestFactory().get(
            reverse("enquire_to_study:enquire_to_study_form")
        )
        view = EnquireToStudyFormView()
        view.setup(request)

        context = view.get_context_data()
        self.assertIn("form", context)


@override_settings(
    RCA_DNR_EMAIL="test@example.com",
    ENQUIRE_TO_STUDY_DESTINATION_EMAILS=["test2@example.com"],
)
class EnquireToStudyFormViewInternalEmailsTest(WagtailPageTestCase):
    def setUp(self):
        EnquireToStudySettings.objects.create(
            # Set to `False` since these tests are not testing `send_user_email_notification`.
            email_submission_notifations=False,
            email_subject="Test email subject",
            email_content="Test email content",
            site_id=Site.objects.get().pk,
        )
        self.form_data = get_form_data(create_programme("Animation", qs_code="105"))

        request = RequestFactory().get(
            reverse("enquire_to_study:enquire_to_study_form")
        )
        middleware = SessionMiddleware(request)
        middleware.process_request(request)
        request.session.save()
        self.view = EnquireToStudyFormView()
        self.view.setup(request)

    @patch("django_recaptcha.fields.client.submit")
    def test_email_is_sent_internally_when_gb_or_ie_and_has_questions(
        self, mocked_submit
    ):
        mocked_submit.return_value = RecaptchaResponse(is_valid=True)

        form = EnquireToStudyForm(data=self.form_data)
        form.is_valid()
        self.view.form_valid(form)
        submission = EnquiryFormSubmission.objects.last()

        self.assertEqual(1, len(mail.outbox))
        email = mail.outbox[0]

        self.assertIn(f"Submission ID: {submission.id!s}", email.body)
        self.assertIn(f"First name: {self.form_data['first_name']}", email.body)
        self.assertIn(f"Last name: {self.form_data['last_name']}", email.body)
        self.assertEqual(["test2@example.com"], email.to)

    @patch("django_recaptcha.fields.client.submit")
    def test_email_is_not_sent_internally_if_not_in_gb_or_ie(self, mocked_submit):
        mocked_submit.return_value = RecaptchaResponse(is_valid=True)

        self.form_data["country_of_residence"] = "PH"

        # Make sure that this is still set.
        self.assertEqual(self.form_data["enquiry_questions"], "What is your name?")

        form = EnquireToStudyForm(data=self.form_data)
        form.is_valid()
        self.view.form_valid(form)
        self.assertEqual(0, len(mail.outbox))

    @patch("django_recaptcha.fields.client.submit")
    def test_email_is_not_sent_if_no_enquiry_questions(self, mocked_submit):
        mocked_submit.return_value = RecaptchaResponse(is_valid=True)

        self.form_data["enquiry_questions"] = ""

        # Make sure that this is still `GB`.
        self.assertEqual(self.form_data["country_of_citizenship"], "GB")

        form = EnquireToStudyForm(data=self.form_data)
        form.is_valid()
        self.view.form_valid(form)
        self.assertEqual(0, len(mail.outbox))


@override_settings(
    QS_API_ENDPOINT="https://qs.example.com/EnquiryApi",
    QS_API_USERNAME="username",
    QS_API_PASSWORD="password",  # pragma: allowlist secret
    RCA_DNR_EMAIL=None,
)
class EnquireToStudyFormViewQSTest(TestCase):
    """Submit the form with the QS API mocked at the HTTP boundary."""

    def setUp(self):
        self.url = reverse("enquire_to_study:enquire_to_study_form")
        self.recognised = create_programme("Animation", qs_code="105")
        self.unrecognised = create_programme("Digital Narrative Arts", qs_code="296")

        self.enterContext(
            patch(
                "django_recaptcha.fields.client.submit",
                return_value=RecaptchaResponse(is_valid=True),
            )
        )
        self.qs_get = self.enterContext(
            patch("rca.enquire_to_study.views.requests.get")
        )
        self.qs_get.return_value.json.return_value = [
            {"code": "105-ma-animation", "codeExternal": "105"}
        ]
        self.qs_post = self.enterContext(
            patch("rca.enquire_to_study.views.requests.post")
        )

    def submit(self, *programmes, **overrides):
        return self.client.post(self.url, get_form_data(*programmes) | overrides)

    def test_enquiry_is_sent_to_qs(self):
        response = self.submit(
            self.recognised,
            country_of_residence="CA",
            country_of_citizenship="DE",
            is_notification_opt_in=True,
        )

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.qs_post.assert_called_once_with(
            "https://qs.example.com/EnquiryApi/studentEnquiries",
            json={
                "FirstName": "Monty",
                "LastName": "Python",
                "EmailAddress": "montypython@holygrail.com",
                "MobileNumber": "1||2125552368",
                "Address": "|||Bristol||",
                "CountryOfResidence": "CAN",
                "CountryOfCitizenship": "GER",
                "subscribedToDirectEmails": True,
                "subscribedToDirectPhoneCalls": False,
                "subscribedToDirectSMS": False,
                "Source": "RCA Website Webform",
                "Intake": "jan-18",
                "Course": "105-ma-animation",
                "Notes": (
                    "Enquiry reason: Fees; Enquiry questions: What is your name?"
                ),
                "tags": [
                    {
                        "TagType": "Source",
                        "Tag": "rca_wf_xx_RCA Webform Submission_xx_xx_xx-xx-xx",
                    }
                ],
                "consents": [
                    {
                        "Consent": True,
                        "ConsentType": "is_read_data_protection_policy",
                    }
                ],
            },
            auth=("username", "password"),
            timeout=10,
        )

    def test_enquiry_is_saved_after_it_is_sent(self):
        self.submit(self.recognised)

        self.qs_post.assert_called_once()
        submission = EnquiryFormSubmission.objects.get()
        self.assertEqual(submission.email, "montypython@holygrail.com")

    @override_settings(QS_API_PASSWORD=None)
    def test_enquiry_is_only_saved_when_qs_is_not_configured(self):
        response = self.submit(self.recognised)

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        self.qs_get.assert_not_called()
        self.qs_post.assert_not_called()
        self.assertEqual(EnquiryFormSubmission.objects.count(), 1)

    def test_visitor_is_not_subscribed_to_emails_unless_they_opt_in(self):
        self.submit(self.recognised)

        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertIs(enquiry["subscribedToDirectEmails"], False)

    def test_notes_only_have_the_reason_when_there_are_no_questions(self):
        self.submit(self.recognised, enquiry_questions="")

        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertEqual(enquiry["Notes"], "Enquiry reason: Fees")

    def test_country_without_an_ioc_code_is_left_out(self):
        # Macau and Gibraltar have no IOC code, so QS isn't told the country.
        response = self.submit(
            self.recognised, country_of_residence="MO", country_of_citizenship="GI"
        )

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertNotIn("CountryOfResidence", enquiry)
        self.assertNotIn("CountryOfCitizenship", enquiry)

    def test_multiple_courses_are_separated_by_commas(self):
        self.qs_get.return_value.json.return_value = [
            {"code": "105-ma-animation", "codeExternal": "105"},
            {"code": "297-ma-design-products", "codeExternal": "297"},
        ]

        self.submit(self.recognised, create_programme("Design Products", "297"))

        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertEqual(enquiry["Course"], "105-ma-animation,297-ma-design-products")

    def test_programmes_sharing_a_qs_course_send_it_once(self):
        self.submit(self.recognised, create_programme("Animation Online", "105"))

        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertEqual(enquiry["Course"], "105-ma-animation")

    def test_unrecognised_programme_is_sent_in_the_notes(self):
        response = self.submit(self.recognised, self.unrecognised)

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertEqual(enquiry["Course"], "105-ma-animation")
        self.assertEqual(
            enquiry["Notes"],
            "Enquiry reason: Fees; "
            "Programmes not found in QS: Digital Narrative Arts MA (296); "
            "Enquiry questions: What is your name?",
        )

    def test_enquiry_is_sent_without_a_course_when_none_are_recognised(self):
        response = self.submit(self.unrecognised)

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertNotIn("Course", enquiry)
        self.assertIn("Digital Narrative Arts MA (296)", enquiry["Notes"])

    def test_each_unrecognised_programme_is_logged_as_its_own_error(self):
        with self.assertLogs("rca.enquire_to_study.views", level="ERROR") as logs:
            self.submit(self.unrecognised, create_programme("Design Products", "297"))

        self.assertCountEqual(
            [record.msg for record in logs.records],
            [
                "Programme not found in QS course list: Digital Narrative Arts MA (296)",
                "Programme not found in QS course list: Design Products MA (297)",
            ],
        )

    def test_visitor_is_asked_to_try_again_when_qs_refuses_a_request(self):
        for name, request in (("courses", self.qs_get), ("enquiry", self.qs_post)):
            with (
                self.subTest(name),
                patch.object(
                    request.return_value,
                    "raise_for_status",
                    side_effect=requests.HTTPError,
                ),
                self.assertLogs("rca.enquire_to_study.views", level="ERROR"),
            ):
                response = self.submit(self.recognised)

                self.assertContains(
                    response,
                    "Sorry, we couldn&#x27;t submit your enquiry. Please try again later.",
                )
                self.assertNotContains(response, "amend the fields highlighted below")
                self.assertContains(response, "montypython@holygrail.com")
                self.assertFalse(EnquiryFormSubmission.objects.exists())

    def test_visitor_is_asked_to_try_again_when_qs_does_not_respond(self):
        for name, request in (("courses", self.qs_get), ("enquiry", self.qs_post)):
            with (
                self.subTest(name),
                patch.object(request, "side_effect", requests.Timeout),
                self.assertLogs("rca.enquire_to_study.views", level="ERROR"),
            ):
                response = self.submit(self.recognised)

                self.assertContains(response, "Please try again later.")
                self.assertFalse(EnquiryFormSubmission.objects.exists())

    def test_recognised_programme_is_sent_as_its_qs_course(self):
        with self.assertNoLogs("rca.enquire_to_study.views", level="ERROR"):
            response = self.submit(self.recognised)

        self.assertEqual(response.status_code, HTTPStatus.FOUND)
        enquiry = self.qs_post.call_args.kwargs["json"]
        self.assertEqual(enquiry["Course"], "105-ma-animation")
        self.assertNotIn("not found in QS", enquiry["Notes"])


class EnquireToStudyFormThanksViewTest(TestCase):
    def test_path_existed(self):
        response = self.client.get(reverse("enquire_to_study:enquire_to_study_thanks"))
        self.assertEqual(response.status_code, HTTPStatus.OK)


class EnquireToStudyFormDeleteViewTest(TestCase):
    def setUp(self):
        # Create a user
        self.user = get_user_model().objects.create_user(
            username="test",
            email="test@email.com",
            password="password",
            is_superuser=True,
        )
        self.user.user_permissions.add(
            Permission.objects.get(codename="access_admin"),
            Permission.objects.get(codename="add_site"),
            Permission.objects.get(codename="change_site"),
            Permission.objects.get(codename="delete_site"),
        )

        # Add submissions
        self.submission__1 = EnquiryFormSubmissionFactory()
        self.submission_2 = EnquiryFormSubmissionFactory()
        self.submission_3 = EnquiryFormSubmissionFactory()
        today = timezone.now()
        seven_days_ago = today - timedelta(days=7)
        self.submission_3.submission_date = seven_days_ago
        self.submission_3.save()

    def test_path_existed(self):
        self.client.login(username="test", password="password")

        response = self.client.get(reverse("enquiretostudy_delete"))
        self.assertEqual(response.status_code, HTTPStatus.OK)

        submissions_count = EnquiryFormSubmission.objects.count()
        self.assertEqual(submissions_count, 3)

    def test_submissions_older_than_seven_days_are_deleted(self):
        self.client.login(username="test", password="password")

        url_helper = EnquiryFormSubmissionAdmin().url_helper
        index_url = url_helper.get_action_url("index")

        response = self.client.post(reverse("enquiretostudy_delete"), follow=True)
        self.assertRedirects(response, index_url, status_code=302)

        submissions_count = EnquiryFormSubmission.objects.count()
        self.assertEqual(submissions_count, 2)
