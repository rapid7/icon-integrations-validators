import re

from icon_plugin_spec.plugin_spec import KomandPluginSpec

from icon_validator.rules.validator import KomandPluginValidator
from icon_validator.exceptions import ValidationException
from icon_validator.rules.lists.lists import active_response_snippet_ids
from icon_validator.snippet.unmarshal import SNPT_FILE_EXTENSION, snpt_file_names


class SnippetNameValidator(KomandPluginValidator):

    # The Extension Library id is the name with "_" turned into "-", and the import link puts the id in a URL
    _NAME_PATTERN = re.compile(r"[A-Za-z0-9_]+")
    _RESERVED_IDS = {snippet_id.lower() for snippet_id in active_response_snippet_ids}

    @staticmethod
    def validate_characters(name: str) -> None:
        if not SnippetNameValidator._NAME_PATTERN.fullmatch(name):
            raise ValidationException(
                f"The snippet name in snippet.spec.yaml ({name}) may only contain letters, numbers and underscores. "
                "The name becomes the snippet's Extension Library id, with '_' turned into '-', "
                "and that id goes into the import link."
            )

    @staticmethod
    def validate_not_reserved(name: str) -> None:
        snippet_id = name.replace("_", "-")
        if snippet_id.lower() in SnippetNameValidator._RESERVED_IDS:
            raise ValidationException(
                f"The snippet name in snippet.spec.yaml ({name}) publishes as {snippet_id}, the id of a Rapid7 "
                "Active Response snippet. Active Response snippets are published through the Active Response "
                "release process from extension-library-content, so pick another name."
            )

    def validate(self, spec: KomandPluginSpec) -> None:
        """
        Checks that the name key in .yaml only contains letters, numbers and underscores,
        that it does not publish under the id of an Active Response snippet,
        and that it is the same as the name of the .snpt file without the .snpt part
        """
        spec_dictionary = spec.spec_dictionary()
        if "name" not in spec_dictionary:
            raise ValidationException("The snippet name is missing in snippet.spec.yaml.")
        name = spec_dictionary["name"]
        if not isinstance(name, str):
            raise ValidationException("The snippet name does not contain a string.")
        SnippetNameValidator.validate_characters(name)
        SnippetNameValidator.validate_not_reserved(name)

        snpt_names = [file_name[:-len(SNPT_FILE_EXTENSION)] for file_name in snpt_file_names(spec.directory)]
        if not snpt_names:
            raise ValidationException("No .snpt snippet file was found to match the snippet name in "
                                      f"snippet.spec.yaml ({name}).")
        if name not in snpt_names:
            raise ValidationException(f"The snippet name in snippet.spec.yaml ({name}) and the name of the "
                                      f".snpt snippet file ({', '.join(snpt_names)}) do not match.")
