import logging
from dataclasses import dataclass
from typing import Any

from django.conf import settings

import requests
from django_countries.ioc_data import IOC_TO_ISO

from .forms import programme_degree_level_label

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class Course:
    code: str
    code_external: str


# django-countries only provides the IOC to ISO mapping.
ISO_TO_IOC = {value: key for key, value in IOC_TO_ISO.items()}


def get_courses() -> list[Course]:
    response = requests.get(
        f"{settings.QS_API_ENDPOINT}/courses",
        auth=(settings.QS_API_USERNAME, settings.QS_API_PASSWORD),
        timeout=10,
    )
    response.raise_for_status()
    response_json = response.json()

    courses = []
    for payload in response_json:
        courses.append(
            Course(code=payload["code"], code_external=payload["codeExternal"])
        )

    return courses


def match_courses(courses: dict[str, str], programmes) -> tuple[list[str], list[str]]:
    course_codes = []
    unrecognised_programmes = []
    for programme in programmes:
        if course_code := courses.get(str(programme.qs_code)):
            course_codes.append(course_code)
        else:
            unrecognised = (
                f"{programme_degree_level_label(programme)} ({programme.qs_code})"
            )
            unrecognised_programmes.append(unrecognised)
            # The programme is part of the message so that Sentry raises a
            # separate issue for each one.
            logger.error(f"Programme not found in QS course list: {unrecognised}")

    return course_codes, unrecognised_programmes


def build_enquiry(form_data: dict[str, Any]) -> dict[str, Any]:
    # Get data from QS student enquiry endpoint for matching up selected programmes
    qs_courses = {course.code_external: course.code for course in get_courses()}
    course_codes, unrecognised_programmes = match_courses(
        qs_courses, form_data["programmes"]
    )

    notes = [f"Enquiry reason: {form_data['enquiry_reason'].reason}"]
    if unrecognised_programmes:
        notes.append(
            f"Programmes not found in QS: {', '.join(unrecognised_programmes)}"
        )
    if enquiry_questions := form_data["enquiry_questions"]:
        notes.append(f"Enquiry questions: {enquiry_questions}")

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
    }

    if course_codes:
        enquiry["Course"] = ",".join(dict.fromkeys(course_codes))

    # QS expects IOC country codes, e.g. CAN rather than CA.
    if country_of_citizenship := ISO_TO_IOC.get(form_data["country_of_citizenship"]):
        enquiry["CountryOfCitizenship"] = country_of_citizenship
    if country_of_residence := ISO_TO_IOC.get(form_data["country_of_residence"]):
        enquiry["CountryOfResidence"] = country_of_residence

    return enquiry


def send_enquiry(enquiry: dict[str, Any]) -> None:
    response = requests.post(
        f"{settings.QS_API_ENDPOINT}/studentEnquiries",
        json=enquiry,
        auth=(settings.QS_API_USERNAME, settings.QS_API_PASSWORD),
        timeout=10,
    )
    # If the response was successful, no Exception will be raised
    response.raise_for_status()
