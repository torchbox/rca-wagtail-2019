# Support runbook

This document describes possible ways in which the system may fail or malfunction, with instructions how to handle and recover from these scenarios.

This runbook is supplementary to the [general 24/7 support runbook](https://intranet.torchbox.com/propositions/design-and-build-proposition/delivering-projects/dedicated-support-team/247-support-out-of-hours-runbook/), with details about project-specific actions which may be necessary for troubleshooting and restoring service.

See also our [incident process](https://intranet.torchbox.com/propositions/design-and-build-proposition/delivering-projects/application-support/incident-process/) if you're not already following this.

**Note: Remove the above intranet references if this project will be supported by the client's team, or handed to a third party for support. Consider whether to incorporate any scenarios from the general runbook in these cases.**

## Support resources

- Git repositories:
  - [Project repository](https://github.com/torchbox/rca-wagtail-2019)
- Papertrail logs:
  - [Production](https://my.papertrailapp.com/systems/rca-production/events)
  - [Development](https://my.papertrailapp.com/systems/rca-staging/events) - note, we do not use staging at all - it's held as a UAT environment.
  - [Development](https://my.papertrailapp.com/systems/rca-development/events)
- [Sentry project](https://sentry.io/organizations/torchbox/issues/?project=1542908)
- S3 buckets:
  - `rca-media2.rca.ac.uk`
  - `buckup-rca-staging`
  - `buckup-rca-development`

## SSO

SSO has been added using `social-auth-app-django`. This handles logging in and creating of the necessary user -- see `SOCIAL_AUTH_PIPELINE` in `rca.settings.base`.

The Azure environment is handled by RCA. If we need to update keys or redirect URLs, we'll need to contact RCA.

## Enquire to study form and QS

The form sends each enquiry to QS. Each award on a programme page (Key details tab, Degree levels) has a QS code, and the form looks it up in the `/courses` list from the QS API. The endpoint is an env var in Heroku.

### Sentry: "Programme not found in QS course list"

A visitor picked a programme whose code isn't in the QS list. The enquiry still goes to QS, but that programme is named in its notes instead of being set as a course. Each programme gets its own Sentry issue.

Compare the code in the error with the QS list:

- If the programme is there under a different code, update the code on the programme page and publish.
- If it isn't there at all, ask RCA to have QS add it.

### Sentry: "Enquiry could not be sent to QS"

QS refused the enquiry or didn't respond. The visitor was asked to try again later, and the enquiry isn't saved in Wagtail. The exception in Sentry has the response status.

If QS is up and it only happens for one start date, check that start date's code. Start dates are snippets in Wagtail, and their QS code is sent as the intake without being checked first. Compare it with the `/Intakes` list from the QS API.

## Personalised CTAs

### CTA Not Appearing

Check the following:

1. **Segment rules**: Verify the user meets segment criteria

- Check `get_segment_adapter(request).get_segments()`

2. **Page type**: Ensure CTA is configured for the current page type

3. **Scheduling**: Verify go-live and expiry dates

- CTAs won't show before go-live or after expiry or if those fields are left blank

4. **Priority**: Only the first matching CTA per type is shown

- Check if another CTA is being selected first

### CTA Showing Incorrectly

1. **Verify segment configuration**: Check if segment rules are too broad
2. **Check page type selection**: Ensure correct page types are selected
3. **Review scheduling**: Confirm dates are set correctly
4. **Clear cache**: If using page caching, clear it
