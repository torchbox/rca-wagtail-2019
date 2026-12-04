from django.test import TestCase
from wagtail.test.utils import WagtailPageTestCase

from rca.home.models import HomePage
from rca.scholarships.factories import (
    ScholarshipFactory,
    ScholarshipFeeStatusFactory,
    ScholarshipFundingFactory,
    ScholarshipLocationFactory,
    ScholarshipsListingPageFactory,
)
from rca.scholarships.models import ScholarshipsListingPage


class TestScholarshipFactory(TestCase):
    def test_factories(self):
        ScholarshipFactory()


class TestScholarshipsTaxonomyFactory(TestCase):
    def test_factories(self):
        ScholarshipFeeStatusFactory()
        ScholarshipFundingFactory()
        ScholarshipLocationFactory()


class TestScholarshipsListingPageFactory(TestCase):
    def test_factories(self):
        ScholarshipsListingPageFactory()


class TestScholarshipsListingPageRules(WagtailPageTestCase):
    def test_can_create(self):
        self.assertCanCreateAt(HomePage, ScholarshipsListingPage)

    def test_singlet(self):
        home_page = HomePage.objects.first()
        ScholarshipsListingPageFactory(parent=home_page)
        # A second ScholarshipsListingPage should not be creatable
        self.assertFalse(ScholarshipsListingPage.can_create_at(home_page))


class TestScholarshipsListingPageFilters(TestCase):
    @classmethod
    def setUpTestData(cls):
        home_page = HomePage.objects.first()
        cls.page = ScholarshipsListingPageFactory(parent=home_page)
        cls.home_status = ScholarshipLocationFactory(title="Home fee status")
        cls.overseas_status = ScholarshipLocationFactory(title="Overseas fee status")
        cls.home_scholarship = ScholarshipFactory(location=cls.home_status)
        cls.overseas_scholarship = ScholarshipFactory(location=cls.overseas_status)

    def get_results(self, params):
        response = self.client.get(self.page.url, params)
        self.assertEqual(response.status_code, 200)
        return response.context["results"], response.context["is_filtered"]

    def test_no_filter_shows_no_results(self):
        results, is_filtered = self.get_results({})
        self.assertFalse(is_filtered)
        self.assertEqual(results, [])

    def test_fee_status_filter_alone_returns_results(self):
        results, is_filtered = self.get_results({"fee-status": self.home_status.slug})
        self.assertTrue(is_filtered)
        self.assertEqual(
            [r["value"]["heading"] for r in results],
            [self.home_scholarship.title],
        )

    def test_programme_filter_alone_returns_results(self):
        programme = self.home_scholarship.eligable_programmes.first()
        results, is_filtered = self.get_results({"programme": programme.slug})
        self.assertTrue(is_filtered)
        self.assertIn(
            self.home_scholarship.title,
            [r["value"]["heading"] for r in results],
        )
