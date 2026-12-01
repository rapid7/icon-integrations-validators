import io
import json
import unittest
from typing import Any, Callable
from unittest.mock import MagicMock, patch

from icon_plugin_spec.plugin_spec import KomandPluginSpec
from parameterized import parameterized

from icon_validator import VERSION
from icon_validator.__main__ import main
from icon_validator.exceptions import ValidationException
from icon_validator.rules.lists.lists import active_response_snippet_ids
from icon_validator.rules.validator import KomandPluginValidator
from icon_validator.validate import validate

# Import snippet validators to pass to tests
from icon_validator.rules.snippet_validators.snippet_directory_name_match_validator import (
    SnippetDirectoryNameMatchValidator,
)
from icon_validator.rules.snippet_validators.snippet_extension_validator import (
    SnippetExtensionValidator,
)
from icon_validator.rules.snippet_validators.snippet_files_validator import (
    SnippetFilesValidator,
)
from icon_validator.rules.snippet_validators.snippet_help_validator import (
    SnippetHelpValidator,
)
from icon_validator.rules.snippet_validators.snippet_name_validator import (
    SnippetNameValidator,
)
from icon_validator.rules.snippet_validators.snippet_python_script_use_validator import (
    SnippetPythonScriptUseValidator,
)
from icon_validator.rules.snippet_validators.snippet_screenshot_validator import (
    SnippetScreenshotValidator,
)
from icon_validator.rules.snippet_validators.snippet_snpt_filename_validator import (
    SnippetSNPTFileNameValidator,
)
from icon_validator.rules.snippet_validators.snippet_snpt_validator import (
    SnippetSNPTFileValidator,
)
from icon_validator.rules.snippet_validators.snippet_title_validator import (
    SnippetTitleValidator,
)

# Import the workflow validators that snippets reuse
from icon_validator.rules.workflow_validators.workflow_description_validator import (
    WorkflowDescriptionValidator,
)
from icon_validator.rules.workflow_validators.workflow_encoding_validator import (
    WorkflowEncodingValidator,
)
from icon_validator.rules.workflow_validators.workflow_version_validator import (
    WorkflowVersionValidator,
)

GOOD_SNIPPET_DIRECTORY = "snippet_examples/Test_Quarantine_asset_with_InsightAgent"
SNIPPET_SPEC = "snippet.spec.yaml"
# icon-validate reads its version from the installed package, which the tests do not need
PACKAGE_VERSION_PATCH = patch("icon_validator.__main__.version", new=lambda _distribution_name: VERSION)


def load_good_snippet() -> dict:
    with open(f"{GOOD_SNIPPET_DIRECTORY}/Test_Quarantine_asset_with_InsightAgent.snpt", encoding="utf-8") as snpt_file:
        return json.load(snpt_file)


class TestSnippetValidate(unittest.TestCase):
    def assert_validation_fails(
        self, validator: KomandPluginValidator, directory_to_test: str, file_to_test: str, message: str
    ) -> None:
        with self.assertRaises(ValidationException) as context:
            validator.validate(KomandPluginSpec(directory_to_test, file_to_test))
        self.assertIn(message, str(context.exception))

    def test_good_snippet_validator(self):
        # Test good snippet, with no extension.png or screenshots. This should pass all validation
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True)
        self.assertFalse(result)

    @PACKAGE_VERSION_PATCH
    @patch("sys.argv", ["icon-validate", GOOD_SNIPPET_DIRECTORY])
    def test_command_with_one_spec_file_should_success(self):
        with self.assertRaises(SystemExit) as context:
            main()
        self.assertEqual(context.exception.code, 0)

    @parameterized.expand([
        ("plugin_and_snippet", "plugin.spec.yaml, snippet.spec.yaml"),
        ("workflow_and_snippet", "workflow.spec.yaml, snippet.spec.yaml"),
    ])
    @PACKAGE_VERSION_PATCH
    @patch("sys.stderr", new_callable=io.StringIO)
    def test_command_with_two_spec_files_should_fail(
        self, directory_name: str, spec_files: str, mock_stderr: io.StringIO
    ):
        directory_to_test = f"snippet_examples/spec_file_tests/{directory_name}"
        with patch("sys.argv", ["icon-validate", directory_to_test]):
            with self.assertRaises(SystemExit) as context:
                main()
        self.assertEqual(context.exception.code, 1)
        self.assertIn(
            f"Path '{directory_to_test}' has more than one spec file: {spec_files}.", mock_stderr.getvalue()
        )

    def test_files_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetFilesValidator()])
        self.assertEqual(result, 0)

    def test_files_validator_missing_snpt_should_fail(self):
        self.assert_validation_fails(
            SnippetFilesValidator(),
            "snippet_examples/snpt_file_tests/missing_snpt",
            SNIPPET_SPEC,
            "Snippet file (.snpt) does not exist",
        )

    def test_files_validator_missing_help_should_fail(self):
        self.assert_validation_fails(
            SnippetFilesValidator(),
            "snippet_examples/files_tests/missing_help",
            SNIPPET_SPEC,
            "File help.md does not exist",
        )

    def test_snpt_file_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetSNPTFileValidator()])
        self.assertEqual(result, 0)

    @parameterized.expand([
        ("missing_snpt", "snippet_examples/snpt_file_tests/missing_snpt", "No .snpt file was found"),
        (
            "two_snpt_files",
            "snippet_examples/snpt_file_tests/two_snpt_files",
            "must contain exactly one .snpt file, found 2: Copy_of_two_snpt_files.snpt, two_snpt_files.snpt",
        ),
        ("invalid_json", "snippet_examples/snpt_file_tests/invalid_json", "invalid_json.snpt is not in JSON format"),
        (
            "not_json_object",
            "snippet_examples/snpt_file_tests/not_json_object",
            "not_json_object.snpt is not a JSON object",
        ),
    ])
    def test_snpt_file_validator_should_fail(self, _name: str, directory_to_test: str, message: str):
        self.assert_validation_fails(SnippetSNPTFileValidator(), directory_to_test, SNIPPET_SPEC, message)

    @parameterized.expand([
        ("missing_name", lambda snippet: snippet.pop("name"), "missing the following keys: name"),
        ("blank_name", lambda snippet: snippet.update(name=" "), "The name key in the .snpt file is not defined"),
        ("name_not_string", lambda snippet: snippet.update(name=1), "The name key in the .snpt file is not defined"),
        ("missing_steps", lambda snippet: snippet.pop("steps"), "missing the following keys: steps"),
        ("empty_steps", lambda snippet: snippet.update(steps=[]), "The .snpt file has no steps"),
        ("steps_not_list", lambda snippet: snippet.update(steps="Find Asset"), "The .snpt file has no steps"),
        (
            "step_not_object",
            lambda snippet: snippet["steps"].insert(0, "Find Asset"),
            "steps[0] in the .snpt file is not a JSON object",
        ),
        ("step_missing_type", lambda snippet: snippet["steps"][1].pop("type"), "The type key in steps[1]"),
        ("step_blank_node_id", lambda snippet: snippet["steps"][0].update(nodeId=""), "The nodeId key in steps[0]"),
        ("summary_not_string", lambda snippet: snippet.update(summary=None), "The summary key in the .snpt file"),
        ("notes_not_string", lambda snippet: snippet.update(notes=None), "The notes key in the .snpt file"),
        ("tags_not_list", lambda snippet: snippet.update(tags="Asset Management"), "The tags key in the .snpt file"),
        ("tag_not_string", lambda snippet: snippet["tags"].append(1), "The tags key in the .snpt file"),
        ("missing_input_schema", lambda snippet: snippet.pop("inputSchema"), "missing the following keys: inputSchema"),
        (
            "output_schema_not_object",
            lambda snippet: snippet.update(outputSchema=[]),
            "The outputSchema key in the .snpt file must be a JSON object",
        ),
        ("graph_missing_edges", lambda snippet: snippet["graph"].pop("edges"), "must contain nodes and edges lists"),
        ("graph_missing_nodes", lambda snippet: snippet["graph"].pop("nodes"), "must contain nodes and edges lists"),
        (
            "name_too_long",
            lambda snippet: snippet.update(name="A" * 101),
            "The name key in the .snpt file is 101 characters long",
        ),
        (
            "input_schema_without_type",
            lambda snippet: snippet.update(inputSchema={}),
            'The inputSchema key in the .snpt file must have a top level "type": "object"',
        ),
        (
            "output_schema_type_not_object",
            lambda snippet: snippet["outputSchema"].update(type="array"),
            'The outputSchema key in the .snpt file must have a top level "type": "object"',
        ),
        (
            "step_node_id_not_uuid",
            lambda snippet: snippet["steps"][0].update(nodeId="find-asset"),
            "The nodeId key in steps[0] of the .snpt file is not a UUID (find-asset)",
        ),
        (
            "step_node_id_not_rfc_4122_variant",
            lambda snippet: snippet["steps"][0].update(nodeId="002d1f08-2660-4508-c63b-2eb8c84de704"),
            "The nodeId key in steps[0] of the .snpt file is not a UUID (002d1f08-2660-4508-c63b-2eb8c84de704)",
        ),
        (
            "step_unknown_type",
            lambda snippet: snippet["steps"][1].update(type="workflow"),
            "The type key in steps[1] of the .snpt file is not a step type InsightConnect can import (workflow)",
        ),
        (
            "node_not_object",
            lambda snippet: snippet["graph"]["nodes"].insert(0, "002d1f08-2660-4508-963b-2eb8c84de704"),
            "graph.nodes[0] in the .snpt file is not a JSON object",
        ),
        (
            "node_missing_node_id",
            lambda snippet: snippet["graph"]["nodes"][1].pop("nodeId"),
            "The nodeId key in graph.nodes[1] of the .snpt file is not defined",
        ),
        (
            "node_parent_node_id_not_uuid",
            lambda snippet: snippet["graph"]["nodes"][0].update(parentNodeId="loop"),
            "The parentNodeId key in graph.nodes[0] of the .snpt file is not a UUID (loop)",
        ),
        (
            "edge_missing_edge_id",
            lambda snippet: snippet["graph"]["edges"][0].pop("edgeId"),
            "The edgeId key in graph.edges[0] of the .snpt file is not defined",
        ),
        (
            "edge_to_node_id_not_uuid",
            lambda snippet: snippet["graph"]["edges"][1].update(toNodeId=""),
            "The toNodeId key in graph.edges[1] of the .snpt file is not a UUID ()",
        ),
        (
            "step_without_node",
            lambda snippet: snippet["steps"][2].update(nodeId="8c4f3b52-6d0e-4f7a-9b1c-2e5d7a9f0c13"),
            "steps[2] in the .snpt file has no node in graph.nodes with its nodeId "
            "(8c4f3b52-6d0e-4f7a-9b1c-2e5d7a9f0c13)",
        ),
        (
            "node_without_step",
            lambda snippet: snippet["graph"]["nodes"].append({"nodeId": "8c4f3b52-6d0e-4f7a-9b1c-2e5d7a9f0c13"}),
            "graph.nodes[9] in the .snpt file has no step in steps with its nodeId "
            "(8c4f3b52-6d0e-4f7a-9b1c-2e5d7a9f0c13)",
        ),
    ])
    def test_snpt_file_validator_fields_should_fail(self, _name: str, break_snippet: Callable, message: str):
        snippet = load_good_snippet()
        break_snippet(snippet)
        with self.assertRaises(ValidationException) as context:
            SnippetSNPTFileValidator.validate_snippet(snippet)
        self.assertIn(message, str(context.exception))

    @parameterized.expand([
        ("name_100_characters", lambda snippet: snippet.update(name="A" * 100)),
        ("node_parent_node_id_null", lambda snippet: snippet["graph"]["nodes"][0].update(parentNodeId=None)),
        ("steps_and_nodes_in_another_order", lambda snippet: snippet["graph"]["nodes"].reverse()),
    ])
    def test_snpt_file_validator_fields_should_success(self, _name: str, change_snippet: Callable):
        snippet = load_good_snippet()
        change_snippet(snippet)
        SnippetSNPTFileValidator.validate_snippet(snippet)

    @parameterized.expand([
        ("lower_case", "002d1f08-2660-4508-963b-2eb8c84de704"),
        ("upper_case", "002D1F08-2660-4508-963B-2EB8C84DE704"),
        ("braces", "{002d1f08-2660-4508-963b-2eb8c84de704}"),
        ("urn_prefix", "urn:uuid:002d1f08-2660-4508-963b-2eb8c84de704"),
        ("upper_case_urn_prefix", "URN:UUID:002d1f08-2660-4508-963b-2eb8c84de704"),
        ("no_hyphens", "002d1f0826604508963b2eb8c84de704"),
    ])
    def test_snpt_file_validator_uuid_should_success(self, _name: str, value: str):
        self.assertTrue(SnippetSNPTFileValidator.is_uuid(value))

    @parameterized.expand([
        ("empty", ""),
        ("not_hex", "002d1f08-2660-4508-963b-2eb8c84de70g"),
        ("hyphen_moved", "002d1f0-82660-4508-963b-2eb8c84de704"),
        ("too_short", "002d1f08-2660-4508-963b-2eb8c84de70"),
        ("ncs_variant", "002d1f08-2660-4508-763b-2eb8c84de704"),
        ("microsoft_variant", "002d1f08-2660-4508-c63b-2eb8c84de704"),
        ("wrong_urn_prefix", "urn:guid:002d1f08-2660-4508-963b-2eb8c84de704"),
        ("non_ascii", "é002d1f08-2660-4508-963b-2eb8c84de704}"),
        ("number", 1),
        ("null", None),
    ])
    def test_snpt_file_validator_uuid_should_fail(self, _name: str, value: Any):
        self.assertFalse(SnippetSNPTFileValidator.is_uuid(value))

    def test_extension_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetExtensionValidator()])
        self.assertEqual(result, 0)

    @parameterized.expand([
        ("extension_not_snippet", "snippet_extension_not_snippet.spec.yaml", "must have a value of snippet"),
        ("no_extension", "snippet_no_extension.spec.yaml", "Snippet extension key is missing"),
        ("no_products", "snippet_no_products.spec.yaml", "must be a list that includes insightconnect"),
        (
            "products_not_insightconnect",
            "snippet_products_not_insightconnect.spec.yaml",
            "must be a list that includes insightconnect",
        ),
    ])
    def test_extension_validator_should_fail(self, _name: str, file_to_test: str, message: str):
        self.assert_validation_fails(
            SnippetExtensionValidator(), "snippet_examples/extension_tests", file_to_test, message
        )

    def test_help_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetHelpValidator()])
        self.assertEqual(result, 0)

    def test_help_validator_missing_header_should_fail(self):
        self.assert_validation_fails(
            SnippetHelpValidator(),
            "snippet_examples/help_tests",
            SNIPPET_SPEC,
            "Help section is missing header: # Key Features.",
        )

    def test_help_validator_help_in_spec_should_fail(self):
        self.assert_validation_fails(
            SnippetHelpValidator(),
            "snippet_examples/help_tests",
            "snippet_with_help.spec.yaml",
            "Help section should exist in help.md and not in the snippet.spec.yaml file.",
        )

    def test_help_validator_initial_workflow_should_fail(self):
        with self.assertRaises(ValidationException) as context:
            SnippetHelpValidator.validate_version_history("# Version History\n\n* 1.0.0 - Initial workflow\n\n")
        self.assertIn("Initial snippet version line is missing: 1.0.0 - Initial snippet.", str(context.exception))

    def test_directory_name_match_and_name_validators_should_success(self):
        result = validate(
            GOOD_SNIPPET_DIRECTORY,
            SNIPPET_SPEC,
            False,
            True,
            [SnippetDirectoryNameMatchValidator(), SnippetNameValidator(), SnippetSNPTFileNameValidator()],
        )
        self.assertEqual(result, 0)

    def test_directory_name_match_validator_should_fail(self):
        self.assert_validation_fails(
            SnippetDirectoryNameMatchValidator(),
            "snippet_examples/name_tests",
            SNIPPET_SPEC,
            "Expected name_tests.snpt",
        )

    def test_name_validator_should_fail(self):
        self.assert_validation_fails(
            SnippetNameValidator(),
            "snippet_examples/name_tests",
            SNIPPET_SPEC,
            "(name_tests) and the name of the .snpt snippet file (Other_Snippet_Name) do not match",
        )

    @parameterized.expand([
        ("no_name", "snippet_no_name.spec.yaml", "The snippet name is missing in snippet.spec.yaml."),
        ("name_not_string", "snippet_name_not_string.spec.yaml", "The snippet name does not contain a string."),
        (
            "name_invalid_characters",
            "snippet_name_invalid_characters.spec.yaml",
            "(Block_IP_#2) may only contain letters, numbers and underscores.",
        ),
        (
            "name_reserved",
            "snippet_name_reserved.spec.yaml",
            "(Quarantine_asset_with_InsightAgent) publishes as Quarantine-asset-with-InsightAgent, the id of a "
            "Rapid7 Active Response snippet",
        ),
    ])
    def test_name_validator_invalid_spec_name_should_fail(self, _name: str, file_to_test: str, message: str):
        self.assert_validation_fails(SnippetNameValidator(), "snippet_examples/name_tests", file_to_test, message)

    @parameterized.expand([
        ("letters_and_underscores", "Block_IP"),
        ("digits", "Block_IP_2"),
        ("only_letters", "Snippet"),
    ])
    def test_name_validator_valid_characters_should_success(self, _name: str, snippet_name: str):
        SnippetNameValidator.validate_characters(snippet_name)

    @parameterized.expand([
        ("ampersand", "Block_IP_&_Domain"),
        ("hash", "Block_IP_#2"),
        ("hyphen", "Foo-Bar"),
        ("space", "Block IP"),
        ("period", "Block.IP"),
        ("slash", "Block/IP"),
        ("non_ascii_letter", "Blöck_IP"),
        ("trailing_newline", "Block_IP\n"),
        ("empty", ""),
    ])
    def test_name_validator_invalid_characters_should_fail(self, _name: str, snippet_name: str):
        with self.assertRaises(ValidationException) as context:
            SnippetNameValidator.validate_characters(snippet_name)
        self.assertIn("may only contain letters, numbers and underscores", str(context.exception))

    @parameterized.expand([
        ("test_prefix", "Test_Quarantine_asset_with_InsightAgent"),
        ("other_product", "Disable_user_with_okta"),
        ("partial_id", "Quarantine_asset"),
    ])
    def test_name_validator_unreserved_name_should_success(self, _name: str, snippet_name: str):
        SnippetNameValidator.validate_not_reserved(snippet_name)

    @parameterized.expand(
        [(snippet_id, snippet_id.replace("-", "_")) for snippet_id in active_response_snippet_ids]
        + [
            ("upper_case", "QUARANTINE_ASSET_WITH_INSIGHTAGENT"),
            ("lower_case", "disable_user_with_azure"),
            ("mixed_case", "Send_Email_With_SMTP"),
        ]
    )
    def test_name_validator_reserved_name_should_fail(self, _name: str, snippet_name: str):
        with self.assertRaises(ValidationException) as context:
            SnippetNameValidator.validate_not_reserved(snippet_name)
        self.assertIn("published through the Active Response release process from extension-library-content, "
                      "so pick another name", str(context.exception))

    def test_name_validator_missing_snpt_should_fail(self):
        self.assert_validation_fails(
            SnippetNameValidator(),
            "snippet_examples/snpt_file_tests/missing_snpt",
            SNIPPET_SPEC,
            "No .snpt snippet file was found to match the snippet name in snippet.spec.yaml (missing_snpt).",
        )

    def test_snpt_filename_validator_should_fail(self):
        self.assert_validation_fails(
            SnippetSNPTFileNameValidator(),
            "snippet_examples/snpt_filename_tests",
            SNIPPET_SPEC,
            "may not contain spaces",
        )

    def test_screenshot_validator_without_screenshots_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetScreenshotValidator()])
        self.assertEqual(result, 0)

    def test_screenshot_validator_with_screenshots_should_success(self):
        directory_to_test = "snippet_examples/screenshot_tests"
        file_to_test = "snippet_with_screenshots.spec.yaml"
        result = validate(directory_to_test, file_to_test, False, True, [SnippetScreenshotValidator()])
        self.assertEqual(result, 0)

    def test_screenshot_validator_unlisted_screenshots_should_fail(self):
        self.assert_validation_fails(
            SnippetScreenshotValidator(),
            "snippet_examples/screenshot_tests",
            "snippet_unlisted_screenshots.spec.yaml",
            "The screenshots key under the resources key does not exist",
        )

    def test_screenshot_validator_listed_screenshots_without_directory_should_fail(self):
        self.assert_validation_fails(
            SnippetScreenshotValidator(),
            "snippet_examples/screenshot_tests_no_directory",
            SNIPPET_SPEC,
            "The screenshots directory could not be found",
        )

    def test_screenshot_validator_mismatched_screenshots_should_fail(self):
        self.assert_validation_fails(
            SnippetScreenshotValidator(),
            "snippet_examples/screenshot_tests",
            "snippet_mismatched_screenshots.spec.yaml",
            "screenshots in snippet_mismatched_screenshots.spec.yaml! The following mismatches were found: "
            "Snippet_Steps.png",
        )

    def test_title_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetTitleValidator()])
        self.assertEqual(result, 0)

    def test_title_validator_for_snpt_name_should_success(self):
        SnippetTitleValidator.validate_snpt_name({"name": "Quarantine Asset with Insight Agent"})

    @parameterized.expand([
        ("ends_with_period", "Copy of quarantine test.", "Title ends with period when it should not in .snpt file."),
        (
            "starts_with_lower_case",
            "copy of Quarantine Test",
            "Title should not start with a lower case letter in .snpt file.",
        ),
        (
            "lower_case_word",
            "Copy of quarantine test",
            "Title contains a lowercase 'quarantine' when it should not in .snpt file.",
        ),
        ("blank", "", "Title must not be blank in .snpt file."),
    ])
    def test_title_validator_for_snpt_name_should_fail(self, _name: str, snippet_name: str, message: str):
        with self.assertRaises(ValidationException) as context:
            SnippetTitleValidator.validate_snpt_name({"name": snippet_name})
        self.assertIn(f"The snippet name in the .snpt file ({snippet_name}) is not a valid title: {message}",
                      str(context.exception))

    @patch("icon_validator.rules.snippet_validators.snippet_title_validator.read_snippet")
    def test_title_validator_checks_snpt_name_should_fail(self, mock_read_snippet: MagicMock):
        snippet = load_good_snippet()
        snippet["name"] = "Copy of quarantine test."
        mock_read_snippet.return_value = snippet
        self.assert_validation_fails(
            SnippetTitleValidator(),
            GOOD_SNIPPET_DIRECTORY,
            SNIPPET_SPEC,
            "The snippet name in the .snpt file (Copy of quarantine test.) is not a valid title",
        )

    def test_title_validator_for_snpt_step_should_fail(self):
        with self.assertRaises(ValidationException) as context:
            SnippetTitleValidator.validate_snpt_titles({"steps": [{"name": "Loop over User RRNs"}]})
        self.assertIn("Title contains a lowercase 'over' when it should not in .snpt file.", str(context.exception))

    @parameterized.expand([
        ("title", SnippetTitleValidator(), "Snippet title is missing."),
        ("version", WorkflowVersionValidator(), "Snippet version is missing."),
        ("description", WorkflowDescriptionValidator(), "Snippet description in yaml is missing."),
    ])
    def test_missing_spec_key_should_fail(self, _name: str, validator: KomandPluginValidator, message: str):
        self.assert_validation_fails(validator, "snippet_examples/missing_keys_tests", SNIPPET_SPEC, message)

    def test_encoding_validator_should_fail(self):
        self.assert_validation_fails(
            WorkflowEncodingValidator(),
            "snippet_examples/encoding_tests",
            "snippet_bad_encoding.spec.yaml",
            "A forbidden character was found in the 'description' field of the snippet_bad_encoding.spec.yaml file",
        )

    def test_python_script_use_validator_should_success(self):
        result = validate(GOOD_SNIPPET_DIRECTORY, SNIPPET_SPEC, False, True, [SnippetPythonScriptUseValidator()])
        self.assertEqual(result, 0)

    def test_python_script_use_validator_finds_python_steps(self):
        snippet = load_good_snippet()
        snippet["steps"].append({
            "nodeId": "8c4f3b52-6d0e-4f7a-9b1c-2e5d7a9f0c13",
            "name": "Run Script",
            "type": "action",
            "metadata": {"plugin": {"name": "python_3_script", "vendor": "rapid7", "version": "4.0.10"}},
        })
        self.assertEqual(SnippetPythonScriptUseValidator().python_plugin_used(snippet), ["Run Script"])
