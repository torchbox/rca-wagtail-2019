import json
import logging
from typing import Any

from django.conf import settings

import requests
from django_countries.ioc_data import IOC_TO_ISO

from .forms import programme_degree_level_label

logger = logging.getLogger(__name__)

# django-countries only provides the IOC to ISO mapping.
ISO_TO_IOC = {value: key for key, value in IOC_TO_ISO.items()}

# QS expect this schema verbatim. Don't change it, including keys whose casing
# differs from the enquiry's.
HEADERS_SCHEMA = {
    "CRMNumber": "string",
    "FirstName": "string",
    "LastName": "string",
    "EmailAddress": "string",
    "Title": "string",
    "Gender": "string",
    "DateOfBirth": "datetime",
    "CountryOfCitizenship": "string",
    "CountryOfResidence": "string",
    "CountryOfBirth": "string",
    "Address": "string",
    "HomePhoneNumber": "string",
    "WorkPhoneNumber": "string",
    "HomeFaxNumber": "string",
    "MobileNumber": "string",
    "isPermanentResident": "boolean",
    "studentInstitutionID": "string",
    "Intake": "string",
    "LevelOfStudy": "string",
    "Faculty": "string",
    "AreaOfStudy": "string",
    "Campus": "string",
    "Department": "string",
    "Course": "string",
    "Notes": "string",
    "Source": "string",
    "ReferralSource": "string",
    "HeatStatus": "string",
    "subscribedtoDirectEmails": "boolean",
    "subscribedtoDirectPhoneCalls": "boolean",
    "subscribedtoDirectSMS": "boolean",
    "tags": {
        "type": "array",
        "items": {"TagType": "string", "Tag": "string"},
    },
    "consents": {
        "type": "array",
        "items": {"Consent": "boolean", "ConsentType": "string"},
    },
    "SurveyResponses": {
        "type": "array",
        "items": {"Question": "string", "Answers": "array<string>"},
    },
    "mappedSurveyAnswers": {
        "type": "array",
        "items": {
            "surveyId": "number",
            "questions": {
                "type": "array",
                "items": {"questionId": "number", "answers": "array<string>"},
            },
        },
    },
    "task": {
        "type": "object",
        "properties": {
            "CreateTask": "boolean",
            "TaskType": "string",
            "TaskDescription": "string",
        },
    },
    "communicationID": "string",
}


REQUIRED_SETTINGS = (
    "QS_HUBSPOT_API_BASE_URL",
    "QS_HUBSPOT_OBJECT_ID",
    "QS_HUBSPOT_TOKEN",
    "QS_HUBSPOT_IMPORT_NAME",
)


def is_configured() -> bool:
    return all(getattr(settings, name) for name in REQUIRED_SETTINGS)


def get_course_name(programme) -> str:
    # QS match courses by name, so this must match the course names in HubSpot.
    return programme_degree_level_label(programme)


def build_enquiry(form_data: dict[str, Any]) -> dict[str, Any]:
    notes = [f"Enquiry reason: {form_data['enquiry_reason'].reason}"]
    if enquiry_questions := form_data["enquiry_questions"]:
        notes.append(f"Enquiry questions: {enquiry_questions}")

    courses = [get_course_name(programme) for programme in form_data["programmes"]]

    enquiry = {
        "FirstName": form_data["first_name"],
        "LastName": form_data["last_name"],
        "EmailAddress": form_data["email"],
        "MobileNumber": f"{form_data['phone_number'].country_code}||{form_data['phone_number'].national_number}",
        "Address": f"|||{form_data['city']}||",
        "subscribedToDirectEmails": form_data["is_notification_opt_in"],
        "subscribedToDirectPhoneCalls": False,
        "subscribedToDirectSMS": False,
        "Source": "RCA Website Webform",
        "Intake": form_data["start_date"].qs_code,
        "Notes": "; ".join(notes),
        "tags": [
            {
                "TagType": "Source",
                "Tag": "rca_wf_xx_RCA Webform Submission_xx_xx_xx-xx-xx",
            }
        ],
        "consents": [
            {
                "Consent": form_data["is_read_data_protection_policy"],
                "ConsentType": "is_read_data_protection_policy",
            }
        ],
        "Course": ",".join(courses),
    }

    # QS expects IOC country codes, e.g. CAN rather than CA.
    if country_of_citizenship := ISO_TO_IOC.get(form_data["country_of_citizenship"]):
        enquiry["CountryOfCitizenship"] = country_of_citizenship
    if country_of_residence := ISO_TO_IOC.get(form_data["country_of_residence"]):
        enquiry["CountryOfResidence"] = country_of_residence

    return enquiry


def send_enquiry(enquiry: dict[str, Any]) -> None:
    response = requests.post(
        f"{settings.QS_HUBSPOT_API_BASE_URL}{settings.QS_HUBSPOT_OBJECT_ID}",
        json={
            "properties": {
                "holding_import_name": settings.QS_HUBSPOT_IMPORT_NAME,
                "raw_row_json": json.dumps(enquiry),
                "raw_headers_json": json.dumps(HEADERS_SCHEMA),
            }
        },
        headers={"Authorization": f"Bearer {settings.QS_HUBSPOT_TOKEN}"},
        timeout=10,
    )
    if not response.ok:
        # A warning, so Sentry keeps it as a breadcrumb instead of a separate issue.
        logger.warning("HubSpot responded %s: %s", response.status_code, response.text)
    response.raise_for_status()
