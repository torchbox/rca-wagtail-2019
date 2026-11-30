from rca.utils.filter import TabStyleFilter


class ProgrammeStyleFilter(TabStyleFilter):
    """
    Custom TabStyleFilter class for ProgrammePages since we want to display the
    string representation of the programme instead of just the title.
    """

    def __iter__(self):
        programmes = self.queryset.model.with_full_titles(
            self.queryset, self.option_value_field
        ).order_by(self.option_value_field)
        for programme in programmes:
            value = getattr(programme, self.option_value_field)
            yield {
                "id": value,
                "title": str(programme),
                "active": bool(value in self.selected_values),
            }
