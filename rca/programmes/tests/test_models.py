from django.test import TestCase

from wagtail.images.tests.utils import get_test_image_file
from wagtail.test.utils import WagtailPageTestCase

import wagtail_factories

from rca.home.models import HomePage
from rca.images.models import CustomImage
from rca.programmes.factories import (
    DegreeLevelFactory,
    ProgrammePageFactory,
    ProgrammeTypeFactory,
)
from rca.programmes.models import (
    ProgrammeIndexPage,
    ProgrammePage,
    ProgrammePageDegreeLevel,
    ProgrammeStudyMode,
)
from rca.scholarships.factories import ScholarshipFactory
from rca.standardpages.models import IndexPage, InformationPage
from rca.utils.tests.utils import QueryCountMixin


class TestProgrammePageFactories(TestCase):
    def test_factories(self):
        ProgrammePageFactory()
        DegreeLevelFactory()
        ProgrammeTypeFactory()


class ProgrammePageTests(WagtailPageTestCase):
    def setUp(self):
        self.home_page = HomePage.objects.first()
        self.user = self.login()
        self.image = CustomImage.objects.create(
            title="Test image",
            file=get_test_image_file(),
        )

    def test_can_create_under_programme_index_page(self):
        self.assertCanCreateAt(ProgrammeIndexPage, ProgrammePage)

    def test_cant_create_under_other_pages(self):
        self.assertCanNotCreateAt(IndexPage, ProgrammePage)
        self.assertCanNotCreateAt(InformationPage, ProgrammePage)
        self.assertCanNotCreateAt(HomePage, ProgrammePage)

    def test_page_count_rules(self):
        # A single programme index should be creatable
        self.assertTrue(ProgrammeIndexPage.can_create_at(self.home_page))
        self.home_page.add_child(
            instance=ProgrammeIndexPage(
                title="programmes",
                slug="programmes",
                introduction="The introduction",
                contact_model_title="Contact us",
                contact_model_image=self.image,
                contact_model_text="Contact us",
                contact_model_url="https://torchbox.com",
            )
        )
        # A second programme index page should not be creatable
        self.assertFalse(ProgrammeIndexPage.can_create_at(self.home_page))


class ProgrammePageDegreeLevelTests(TestCase):
    def setUp(self):
        self.home_page = HomePage.objects.first()
        self.page = ProgrammePageFactory(
            parent=self.home_page, title="Contemporary Art Practice"
        )
        self.ma = DegreeLevelFactory(title="MA")
        self.mfa = DegreeLevelFactory(title="MFA")

    def test_a_page_can_have_multiple_degree_level_entries(self):
        ProgrammePageDegreeLevel.objects.create(
            source_page=self.page, level=self.ma, qs_code=105
        )
        ProgrammePageDegreeLevel.objects.create(
            source_page=self.page, level=self.mfa, qs_code=106
        )

        self.assertEqual(self.page.degree_levels.count(), 2)
        self.assertEqual(
            set(self.page.degree_levels.values_list("level__title", flat=True)),
            {"MA", "MFA"},
        )

    def test_each_degree_level_entry_stores_its_own_details_independently(self):
        ma_entry = ProgrammePageDegreeLevel.objects.create(
            source_page=self.page,
            level=self.ma,
            qs_code=105,
            credits="180",
            time="1 year",
        )
        mfa_entry = ProgrammePageDegreeLevel.objects.create(
            source_page=self.page,
            level=self.mfa,
            qs_code=106,
            credits="360",
            time="2 years",
        )

        # Editing one entry's values must not affect the other's.
        ma_entry.credits = "999"
        ma_entry.save()

        mfa_entry.refresh_from_db()
        self.assertEqual(mfa_entry.credits, "360")

    def test_each_degree_level_entry_can_have_its_own_programme_specification(self):
        ma_spec = wagtail_factories.DocumentFactory(title="MA Programme Specification")
        mfa_spec = wagtail_factories.DocumentFactory(
            title="MFA Programme Specification"
        )

        ma_entry = ProgrammePageDegreeLevel.objects.create(
            source_page=self.page,
            level=self.ma,
            qs_code=105,
            programme_specification=ma_spec,
        )
        mfa_entry = ProgrammePageDegreeLevel.objects.create(
            source_page=self.page,
            level=self.mfa,
            qs_code=106,
            programme_specification=mfa_spec,
        )

        self.assertEqual(ma_entry.programme_specification, ma_spec)
        self.assertEqual(mfa_entry.programme_specification, mfa_spec)
        self.assertNotEqual(
            ma_entry.programme_specification_id,
            mfa_entry.programme_specification_id,
        )

    def test_cannot_add_duplicate_degree_level_to_the_same_page(self):
        existing = ProgrammePageDegreeLevel.objects.create(
            source_page=self.page, level=self.ma, qs_code=105
        )

        edit_handler = ProgrammePage.get_edit_handler()
        form_class = edit_handler.get_form_class()
        form = form_class(instance=self.page)
        formset = form.formsets["degree_levels"]
        prefix = formset.prefix

        # Existing "MA" entry, unchanged, plus a second, new "MA" entry.
        data = {
            f"{prefix}-TOTAL_FORMS": "2",
            f"{prefix}-INITIAL_FORMS": "1",
            f"{prefix}-MIN_NUM_FORMS": "1",
            f"{prefix}-MAX_NUM_FORMS": "1000",
            f"{prefix}-0-level": str(self.ma.pk),
            f"{prefix}-0-qs_code": "105",
            f"{prefix}-0-id": str(existing.pk),
            f"{prefix}-0-ORDER": "1",
            f"{prefix}-1-level": str(self.ma.pk),
            f"{prefix}-1-qs_code": "106",
            f"{prefix}-1-id": "",
            f"{prefix}-1-ORDER": "2",
        }

        bound_formset = formset.__class__(data, instance=self.page, prefix=prefix)

        self.assertFalse(bound_formset.is_valid())
        self.assertEqual(ProgrammePageDegreeLevel.objects.count(), 1)


class TestProgrammeStudyMode(TestCase):
    def test_cannot_create_more_than_two_instances(self):
        """
        We already have two ProgrammeStudyMode instances created
        as part of a data migration. Attempting to create a third
        should raise a ValueError.
        """
        self.assertEqual(ProgrammeStudyMode.objects.count(), 2)

        with self.assertRaises(ValueError):
            ProgrammeStudyMode.objects.create(title="Online")

        with self.assertRaises(ValueError):
            mode = ProgrammeStudyMode(title="Hybrid")
            mode.save()


class ProgrammePageScholarshipItemsTests(QueryCountMixin, TestCase):
    def setUp(self):
        home_page = HomePage.objects.first()
        self.page = ProgrammePageFactory(parent=home_page, title="Sculpture")
        self.ma = DegreeLevelFactory(title="MA")
        self.mfa = DegreeLevelFactory(title="MFA")

        self.multi_level = ProgrammePageFactory(
            parent=home_page, title="Contemporary Art Practice", degree_level=None
        )
        ProgrammePageDegreeLevel.objects.create(
            source_page=self.multi_level, level=self.mfa, sort_order=1
        )
        ProgrammePageDegreeLevel.objects.create(
            source_page=self.multi_level, level=self.ma, sort_order=0
        )
        self.single_level = ProgrammePageFactory(
            parent=home_page, title="Painting", degree_level=self.ma
        )
        self.no_level = ProgrammePageFactory(
            parent=home_page, title="Print", degree_level=None
        )
        self.draft = ProgrammePageFactory(parent=home_page, title="Draft", live=False)

        self.scholarship = ScholarshipFactory(
            eligable_programmes=[
                self.page,
                self.multi_level,
                self.single_level,
                self.no_level,
                self.draft,
            ]
        )

    def eligible_programmes(self):
        page = ProgrammePage.objects.get(pk=self.page.pk)
        [item] = page.scholarship_items
        return item["value"]["eligible_programmes"].split(", ")

    def test_eligible_programmes_are_listed_by_full_title(self):
        self.assertCountEqual(
            self.eligible_programmes(),
            [
                str(ProgrammePage.objects.get(pk=self.page.pk)),
                "Contemporary Art Practice MA/MFA",
                "Painting MA",
                "Print ",
            ],
        )

    def test_draft_programmes_are_not_listed(self):
        self.assertNotIn("Draft", " ".join(self.eligible_programmes()))

    def test_query_count_does_not_grow_with_eligible_programmes(self):
        self.assertQueryCountDoesNotGrow(
            # A fresh page each time, as scholarship_items is a cached_property.
            action=lambda: ProgrammePage.objects.get(pk=self.page.pk).scholarship_items,
            grow=lambda: self.scholarship.eligable_programmes.add(
                *ProgrammePageFactory.create_batch(5, parent=HomePage.objects.first())
            ),
        )


class ProgrammePageFullTitlesTests(TestCase):
    """full_titles() must give the same label as full_title for every page."""

    def test_full_titles_match_full_title(self):
        home_page = HomePage.objects.first()
        ma = DegreeLevelFactory(title="MA")
        mfa = DegreeLevelFactory(title="MFA")

        def add_levels(page, *levels):
            for sort_order, level in enumerate(levels):
                ProgrammePageDegreeLevel.objects.create(
                    source_page=page, level=level, sort_order=sort_order
                )
            return page

        pages = [
            add_levels(
                ProgrammePageFactory(parent=home_page, degree_level=None), ma, mfa
            ),
            ProgrammePageFactory(parent=home_page, degree_level=ma),
            ProgrammePageFactory(parent=home_page, degree_level=None),
            # A degree level row whose level has been deleted is skipped.
            add_levels(
                ProgrammePageFactory(parent=home_page, degree_level=ma), None, mfa
            ),
            # Degree level rows take priority over the single degree_level.
            add_levels(ProgrammePageFactory(parent=home_page, degree_level=ma), mfa),
        ]

        titles = ProgrammePage.full_titles([page.pk for page in pages])

        for page in pages:
            with self.subTest(page=page.title):
                self.assertEqual(
                    titles[page.pk], ProgrammePage.objects.get(pk=page.pk).full_title
                )

    def test_no_page_ids(self):
        self.assertEqual(ProgrammePage.full_titles([]), {})
