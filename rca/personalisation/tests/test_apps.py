from django.test import RequestFactory, TestCase

from wagtail import hooks
from wagtail.admin.userbar import apply_userbar_hooks

from wagtail_personalisation import wagtail_hooks as wp_hooks

from rca.personalisation.factories import SegmentFactory


class RemoveSegmentUserbarLinksTests(TestCase):
    def test_segment_link_hook_is_not_registered(self):
        self.assertNotIn(
            wp_hooks.add_segment_link_items,
            hooks.get_hooks("construct_wagtail_userbar"),
        )

    def test_userbar_hooks_run_without_adding_segment_links(self):
        # Wagtail 8.1 calls every userbar hook with (request, items, page).
        # The two-argument segment hook would raise a TypeError here if it
        # were still registered.
        SegmentFactory()
        items = []

        apply_userbar_hooks(RequestFactory().get("/"), items, None)

        self.assertEqual(items, [])
