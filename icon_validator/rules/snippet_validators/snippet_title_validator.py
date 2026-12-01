from icon_plugin_spec.plugin_spec import KomandPluginSpec

from icon_validator.rules.validator import KomandPluginValidator
from icon_validator.exceptions import ValidationException
from icon_validator.rules.workflow_validators.workflow_title_validator import WorkflowTitleValidator
from icon_validator.snippet.unmarshal import read_snippet


class SnippetTitleValidator(KomandPluginValidator):

    @staticmethod
    def get_title_from_spec(spec: KomandPluginSpec) -> str:
        if "title" not in spec.spec_dictionary():
            raise ValidationException("Snippet title is missing.")

        return spec.spec_dictionary()["title"]

    @staticmethod
    def validate_snpt_name(snippet: dict) -> None:
        """
        Checks the snippet name in the .snpt file, which is what the snippet is called once it is imported,
        with the same title rules as the spec title
        """
        name = snippet.get("name")
        try:
            WorkflowTitleValidator.validate_title(name, ".snpt")
        except ValidationException as error:
            raise ValidationException(
                f"The snippet name in the .snpt file ({name}) is not a valid title: {error}"
            ) from error

    @staticmethod
    def validate_snpt_titles(snippet: dict) -> None:
        """
        Checks the step names in the .snpt file with the same title rules as the spec title
        """
        steps = snippet.get("steps")
        if not isinstance(steps, list):
            # SnippetSNPTFileValidator reports a missing or malformed steps key
            return
        for step in steps:
            if isinstance(step, dict):
                WorkflowTitleValidator.validate_title(step.get("name"), ".snpt")

    def validate(self, spec: KomandPluginSpec) -> None:
        """
        Checks that title is not blank.
        Checks that title does not end with a period.
        Checks that title does not start with a lower case letter.
        Checks that title does not start with a space.
        Checks that title is properly capitalized.
        Checks the snippet name and the step names in the .snpt file with the same rules.
        """
        WorkflowTitleValidator.validate_title(SnippetTitleValidator.get_title_from_spec(spec), ".spec")
        snippet = read_snippet(spec.directory)
        SnippetTitleValidator.validate_snpt_name(snippet)
        SnippetTitleValidator.validate_snpt_titles(snippet)
