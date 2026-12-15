import json
from http import HTTPStatus
from pathlib import Path
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase, override_settings

import requests
from phonenumber_field.phonenumber import PhoneNumber

from rca.enquire_to_study import qs
from rca.enquire_to_study.models import EnquiryReason, StartDate
from rca.programmes.models import DegreeLevel, ProgrammePage, ProgrammePageDegreeLevel

# Copied from QS's spec, so that any change to qs.HEADERS_SCHEMA fails the tests.
QS_HEADERS_SCHEMA = json.loads(
    (Path(__file__).parent / "hubspot_headers_schema.json").read_text()
)

HUBSPOT_SETTINGS = {
    "QS_HUBSPOT_API_BASE_URL": "https://hubspot.example.com/crm/v3/objects/",
    "QS_HUBSPOT_OBJECT_ID": "2-123",
    "QS_HUBSPOT_TOKEN": "pat-token",  # pragma: allowlist secret
    "QS_HUBSPOT_IMPORT_NAME": "Enquiry API Import - RCA Website Webform",
}


def make_programme(title, level="MA"):
    return ProgrammePageDegreeLevel(
        source_page=ProgrammePage(title=title), level=DegreeLevel(title=level)
    )


def get_form_data(**overrides):
    return {
        "first_name": "Monty",
        "last_name": "Python",
        "email": "montypython@holygrail.com",
        "phone_number": PhoneNumber.from_string("+12125552368"),
        "country_of_residence": "CA",
        "city": "Bristol",
        "country_of_citizenship": "DE",
        "programmes": [make_programme("Animation")],
        "start_date": StartDate(qs_code="jan-18"),
        "enquiry_reason": EnquiryReason(reason="Fees"),
        "enquiry_questions": "What is your name?",
        "is_read_data_protection_policy": True,
        "is_notification_opt_in": True,
    } | overrides


@override_settings(**HUBSPOT_SETTINGS)
class IsConfiguredTest(SimpleTestCase):
    def test_configured_when_every_setting_is_set(self):
        self.assertTrue(qs.is_configured())

    def test_not_configured_when_any_setting_is_missing(self):
        for name in qs.REQUIRED_SETTINGS:
            for value in (None, ""):
                with (
                    self.subTest(name=name, value=value),
                    override_settings(**{name: value}),
                ):
                    self.assertFalse(qs.is_configured())


class GetCourseNameTest(TestCase):
    def test_course_name_is_the_programme_title_and_degree_level(self):
        programme = make_programme("Animation", level="MRes")

        self.assertEqual(qs.get_course_name(programme), "Animation MRes")


class BuildEnquiryTest(TestCase):
    def test_enquiry(self):
        self.assertEqual(
            qs.build_enquiry(get_form_data()),
            {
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
                "Course": "Animation MA",
                "Notes": "Enquiry reason: Fees; Enquiry questions: What is your name?",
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
        )

    def test_visitor_is_not_subscribed_to_emails_unless_they_opt_in(self):
        enquiry = qs.build_enquiry(get_form_data(is_notification_opt_in=False))

        self.assertIs(enquiry["subscribedToDirectEmails"], False)

    def test_notes_only_have_the_reason_when_there_are_no_questions(self):
        enquiry = qs.build_enquiry(get_form_data(enquiry_questions=""))

        self.assertEqual(enquiry["Notes"], "Enquiry reason: Fees")

    def test_multiple_courses_are_separated_by_commas(self):
        programmes = [make_programme("Animation"), make_programme("Design Products")]

        enquiry = qs.build_enquiry(get_form_data(programmes=programmes))

        self.assertEqual(enquiry["Course"], "Animation MA,Design Products MA")

    def test_country_without_an_ioc_code_is_left_out(self):
        # Macau and Gibraltar have no IOC code, so QS isn't told the country.
        enquiry = qs.build_enquiry(
            get_form_data(country_of_residence="MO", country_of_citizenship="GI")
        )

        self.assertNotIn("CountryOfResidence", enquiry)
        self.assertNotIn("CountryOfCitizenship", enquiry)


@override_settings(**HUBSPOT_SETTINGS)
class SendEnquiryTest(SimpleTestCase):
    enquiry = {"FirstName": "Monty", "Course": "Animation MA"}

    def setUp(self):
        self.post = self.enterContext(patch("rca.enquire_to_study.qs.requests.post"))

    def sent_properties(self):
        return self.post.call_args.kwargs["json"]["properties"]

    def test_enquiry_is_posted_to_the_object_with_the_token(self):
        qs.send_enquiry(self.enquiry)

        self.post.assert_called_once()
        self.assertEqual(
            self.post.call_args.args,
            ("https://hubspot.example.com/crm/v3/objects/2-123",),
        )
        self.assertEqual(
            self.post.call_args.kwargs["headers"], {"Authorization": "Bearer pat-token"}
        )
        self.assertEqual(self.post.call_args.kwargs["timeout"], 10)

    def test_import_name_is_sent(self):
        qs.send_enquiry(self.enquiry)

        self.assertEqual(
            self.sent_properties()["holding_import_name"],
            "Enquiry API Import - RCA Website Webform",
        )

    def test_enquiry_is_sent_as_a_json_string(self):
        qs.send_enquiry(self.enquiry)

        raw_row_json = self.sent_properties()["raw_row_json"]
        self.assertIsInstance(raw_row_json, str)
        self.assertEqual(json.loads(raw_row_json), self.enquiry)

    def test_schema_is_sent_as_a_json_string(self):
        qs.send_enquiry(self.enquiry)

        raw_headers_json = self.sent_properties()["raw_headers_json"]
        self.assertIsInstance(raw_headers_json, str)
        self.assertEqual(json.loads(raw_headers_json), QS_HEADERS_SCHEMA)

    def test_hubspot_response_is_logged_before_raising_when_refused(self):
        response = self.post.return_value
        response.ok = False
        response.status_code = HTTPStatus.BAD_REQUEST
        response.text = '{"message": "Property values were not valid"}'
        response.raise_for_status.side_effect = requests.HTTPError

        with (
            self.assertLogs("rca.enquire_to_study.qs", level="WARNING") as logs,
            self.assertRaises(requests.HTTPError),
        ):
            qs.send_enquiry(self.enquiry)

        self.assertEqual(
            [record.getMessage() for record in logs.records],
            ['HubSpot responded 400: {"message": "Property values were not valid"}'],
        )

    def test_nothing_is_logged_when_accepted(self):
        self.post.return_value.ok = True

        with self.assertNoLogs("rca.enquire_to_study.qs"):
            qs.send_enquiry(self.enquiry)
