import string
from typing import Any, List

from icon_plugin_spec.plugin_spec import KomandPluginSpec

from icon_validator.rules.validator import KomandPluginValidator
from icon_validator.exceptions import ValidationException
from icon_validator.snippet.unmarshal import read_snippet


class SnippetSNPTFileValidator(KomandPluginValidator):

    # The keys InsightConnect needs to import a snippet from a .snpt file
    _REQUIRED_KEYS = ["name", "summary", "tags", "notes", "inputSchema", "outputSchema", "steps", "graph"]
    _REQUIRED_STEP_KEYS = ["nodeId", "name", "type"]
    # The import rejects a longer snippet name
    _MAX_NAME_LENGTH = 100
    # The step types the import accepts
    _STEP_TYPES = [
        "trigger_plugin", "trigger_api", "trigger_api_idr", "trigger_api_vm", "trigger_api_log_alert",
        "trigger_aba_alert", "trigger_api_vm_webhook", "trigger_chatops", "trigger_cis", "action", "join", "artifact",
        "human_decision", "automated_decision", "loop", "filter", "pattern_match", "break", "action_chatops",
        "decision_chatops", "helpers", "snippet", "case_management",
    ]

    @staticmethod
    def is_uuid(value: Any) -> bool:
        """
        Checks a value the way the import checks its IDs: as a UUID in the form
        xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx (also accepted with a urn:uuid: prefix, in braces,
        or without the hyphens), whose variant is the RFC 4122 one
        """
        if not isinstance(value, str) or not value.isascii():
            return False
        if len(value) == 45 and value[:9].lower() == "urn:uuid:":
            value = value[9:]
        elif len(value) == 38:
            value = value[1:37]
        if len(value) == 36:
            if any(value[index] != "-" for index in (8, 13, 18, 23)):
                return False
            value = value.replace("-", "")
        if len(value) != 32 or any(character not in string.hexdigits for character in value):
            return False
        # The RFC 4122 variant sets the top two bits of the ninth byte to 10
        return int(value[16], 16) & 0b1100 == 0b1000

    @staticmethod
    def validate_keys_exist(snippet: dict) -> None:
        missing_keys = [key for key in SnippetSNPTFileValidator._REQUIRED_KEYS if key not in snippet]
        if missing_keys:
            raise ValidationException(
                f"The .snpt file is missing the following keys: {', '.join(missing_keys)}. "
                "Try exporting the snippet again."
            )

    @staticmethod
    def validate_name(name: Any) -> None:
        if not isinstance(name, str) or not name.strip():
            raise ValidationException("The name key in the .snpt file is not defined. Try exporting the snippet again.")
        if len(name) > SnippetSNPTFileValidator._MAX_NAME_LENGTH:
            raise ValidationException(
                f"The name key in the .snpt file is {len(name)} characters long. InsightConnect imports a snippet "
                f"name of up to {SnippetSNPTFileValidator._MAX_NAME_LENGTH} characters."
            )

    @staticmethod
    def validate_summary_and_notes(snippet: dict) -> None:
        # The summary and notes keys may be blank strings
        for key in ("summary", "notes"):
            if not isinstance(snippet[key], str):
                raise ValidationException(
                    f"The {key} key in the .snpt file is not defined. Try exporting the snippet again."
                )

    @staticmethod
    def validate_tags(tags: Any) -> None:
        if not isinstance(tags, list) or not all(isinstance(tag, str) for tag in tags):
            raise ValidationException(
                "The tags key in the .snpt file must be a list of strings. Try exporting the snippet again."
            )

    @staticmethod
    def validate_schemas(snippet: dict) -> None:
        for key in ("inputSchema", "outputSchema"):
            if not isinstance(snippet[key], dict):
                raise ValidationException(
                    f"The {key} key in the .snpt file must be a JSON object. Try exporting the snippet again."
                )
            if snippet[key].get("type") != "object":
                raise ValidationException(
                    f'The {key} key in the .snpt file must have a top level "type": "object". '
                    "Try exporting the snippet again."
                )

    @staticmethod
    def validate_steps(steps: Any) -> None:
        if not isinstance(steps, list) or not steps:
            raise ValidationException(
                "The .snpt file has no steps. A snippet needs at least one step. Try exporting the snippet again."
            )
        for index, step in enumerate(steps):
            if not isinstance(step, dict):
                raise ValidationException(
                    f"steps[{index}] in the .snpt file is not a JSON object. Try exporting the snippet again."
                )
            for key in SnippetSNPTFileValidator._REQUIRED_STEP_KEYS:
                value = step.get(key)
                if not isinstance(value, str) or not value:
                    raise ValidationException(
                        f"The {key} key in steps[{index}] of the .snpt file is not defined. "
                        "Try exporting the snippet again."
                    )
            if not SnippetSNPTFileValidator.is_uuid(step["nodeId"]):
                raise ValidationException(
                    f"The nodeId key in steps[{index}] of the .snpt file is not a UUID ({step['nodeId']}). "
                    "Try exporting the snippet again."
                )
            if step["type"] not in SnippetSNPTFileValidator._STEP_TYPES:
                raise ValidationException(
                    f"The type key in steps[{index}] of the .snpt file is not a step type InsightConnect can import "
                    f"({step['type']}). Try exporting the snippet again."
                )

    @staticmethod
    def validate_graph(graph: Any) -> None:
        if (
            not isinstance(graph, dict)
            or not isinstance(graph.get("nodes"), list)
            or not isinstance(graph.get("edges"), list)
        ):
            raise ValidationException(
                "The graph key in the .snpt file must contain nodes and edges lists. Try exporting the snippet again."
            )
        SnippetSNPTFileValidator.validate_graph_ids(graph["nodes"], "nodes", "nodeId", ["parentNodeId"])
        SnippetSNPTFileValidator.validate_graph_ids(
            graph["edges"], "edges", "edgeId", ["parentNodeId", "fromNodeId", "toNodeId"]
        )

    @staticmethod
    def validate_graph_ids(items: list, list_name: str, id_key: str, other_id_keys: List[str]) -> None:
        """
        Checks that each graph node or edge has its own ID, and that the IDs it has are UUIDs.
        The import needs the id_key, and checks the other_id_keys only when they are set
        """
        for index, item in enumerate(items):
            if not isinstance(item, dict):
                raise ValidationException(
                    f"graph.{list_name}[{index}] in the .snpt file is not a JSON object. "
                    "Try exporting the snippet again."
                )
            if item.get(id_key) is None:
                raise ValidationException(
                    f"The {id_key} key in graph.{list_name}[{index}] of the .snpt file is not defined. "
                    "Try exporting the snippet again."
                )
            for key in [id_key] + other_id_keys:
                value = item.get(key)
                if value is not None and not SnippetSNPTFileValidator.is_uuid(value):
                    raise ValidationException(
                        f"The {key} key in graph.{list_name}[{index}] of the .snpt file is not a UUID ({value}). "
                        "Try exporting the snippet again."
                    )

    @staticmethod
    def validate_steps_match_nodes(steps: list, nodes: list) -> None:
        """
        The import needs one graph node for each step, with the same nodeId
        """
        node_ids = [node["nodeId"] for node in nodes]
        step_ids = [step["nodeId"] for step in steps]
        for index, step_id in enumerate(step_ids):
            if step_id not in node_ids:
                raise ValidationException(
                    f"steps[{index}] in the .snpt file has no node in graph.nodes with its nodeId ({step_id}). "
                    "Try exporting the snippet again."
                )
        for index, node_id in enumerate(node_ids):
            if node_id not in step_ids:
                raise ValidationException(
                    f"graph.nodes[{index}] in the .snpt file has no step in steps with its nodeId ({node_id}). "
                    "Try exporting the snippet again."
                )

    @staticmethod
    def validate_snippet(snippet: dict) -> None:
        SnippetSNPTFileValidator.validate_keys_exist(snippet)
        SnippetSNPTFileValidator.validate_name(snippet["name"])
        SnippetSNPTFileValidator.validate_summary_and_notes(snippet)
        SnippetSNPTFileValidator.validate_tags(snippet["tags"])
        SnippetSNPTFileValidator.validate_schemas(snippet)
        SnippetSNPTFileValidator.validate_steps(snippet["steps"])
        SnippetSNPTFileValidator.validate_graph(snippet["graph"])
        SnippetSNPTFileValidator.validate_steps_match_nodes(snippet["steps"], snippet["graph"]["nodes"])

    def validate(self, spec: KomandPluginSpec) -> None:
        """
        Checks that the directory has exactly one .snpt file, that it is JSON,
        that it has the keys InsightConnect needs to import the snippet,
        and that it passes the import's checks on the name, schemas, step types, IDs and graph nodes
        """
        SnippetSNPTFileValidator.validate_snippet(read_snippet(spec.directory))
