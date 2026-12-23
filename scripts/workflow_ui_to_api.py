"""Convert ComfyUI UI workflows (including subgraphs) to API prompt dicts."""
from __future__ import annotations

import copy
import json
from pathlib import Path
from typing import Any

FRONTEND = {
    "Note",
    "MarkdownNote",
    "Reroute",
    "PrimitiveNode",
    "GetNode",
    "SetNode",
    "PixaromaNote",
    "PixaromaLabel",
    "PixaromaInfo",
}

WIDGET_KINDS = {"INT", "FLOAT", "STRING", "BOOLEAN", "COMBO"}


def load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def normalize_links(raw_links: list) -> list[dict]:
    out = []
    for link in raw_links or []:
        if isinstance(link, dict):
            out.append(
                {
                    "id": link.get("id"),
                    "origin_id": link.get("origin_id"),
                    "origin_slot": link.get("origin_slot"),
                    "target_id": link.get("target_id"),
                    "target_slot": link.get("target_slot"),
                    "type": link.get("type"),
                }
            )
        elif isinstance(link, list) and len(link) >= 5:
            out.append(
                {
                    "id": link[0],
                    "origin_id": link[1],
                    "origin_slot": link[2],
                    "target_id": link[3],
                    "target_slot": link[4],
                    "type": link[5] if len(link) > 5 else None,
                }
            )
    return out


def widget_input_names(class_info: dict | None) -> list[str]:
    if not class_info:
        return []
    names: list[str] = []
    inputs = class_info.get("input") or {}
    for section in ("required", "optional"):
        block = inputs.get(section) or {}
        for name, spec in block.items():
            if not isinstance(spec, list) or not spec:
                continue
            kind = spec[0]
            extra = spec[1] if len(spec) > 1 and isinstance(spec[1], dict) else {}
            if extra.get("forceInput"):
                continue
            if isinstance(kind, list) or kind in WIDGET_KINDS:
                names.append(name)
                if kind == "INT" and name in {"seed", "noise_seed"}:
                    names.append("__control_after_generate__")
                elif kind == "INT" and extra.get("control_after_generate"):
                    names.append("__control_after_generate__")
    return names


def node_widget_map(node: dict, class_info: dict | None) -> dict[str, Any]:
    named = node.get("widgets_values_named")
    values = node.get("widgets_values")
    if isinstance(named, dict) and named:
        mapped = {k: v for k, v in named.items() if k != "control_after_generate"}
        # Named stores can lag the positional array after a class gains a widget.
        if isinstance(values, list):
            names = widget_input_names(class_info)
            idx = 0
            for name in names:
                if idx >= len(values):
                    break
                if name == "__control_after_generate__":
                    idx += 1
                    continue
                mapped.setdefault(name, values[idx])
                idx += 1
        return mapped

    values = node.get("widgets_values")
    if isinstance(values, dict):
        return dict(values)
    if not isinstance(values, list):
        return {}

    names = widget_input_names(class_info)
    mapped: dict[str, Any] = {}
    idx = 0
    for name in names:
        if idx >= len(values):
            break
        if name == "__control_after_generate__":
            idx += 1
            continue
        mapped[name] = values[idx]
        idx += 1
    if not mapped and values:
        # Fallback: zip remaining node input widget slots in order.
        widget_slots = [
            inp.get("name")
            for inp in (node.get("inputs") or [])
            if inp.get("widget")
        ]
        for i, name in enumerate(widget_slots):
            if i < len(values):
                mapped[name] = values[i]
        if not mapped:
            for i, value in enumerate(values):
                mapped[f"__pos_{i}"] = value
    return mapped


class Flattener:
    def __init__(self, workflow: dict):
        self.workflow = workflow
        self.subgraphs = {
            sg["id"]: sg
            for sg in ((workflow.get("definitions") or {}).get("subgraphs") or [])
            if sg.get("id")
        }
        self.nodes: dict[str, dict] = {}
        self.links: list[dict] = []
        self._link_seq = 1
        self._outputs: dict[tuple[str, int], tuple[str, int]] = {}

    def flatten(self) -> tuple[dict[str, dict], list[dict]]:
        top_nodes = self.workflow.get("nodes") or []
        top_links = normalize_links(self.workflow.get("links") or [])
        self._ingest_graph(top_nodes, top_links, prefix="", outer_inputs=None)
        return self.nodes, self.links

    def _new_link_id(self) -> int:
        lid = self._link_seq
        self._link_seq += 1
        return lid

    def _ingest_graph(
        self,
        nodes: list[dict],
        links: list[dict],
        prefix: str,
        outer_inputs: dict[int, tuple[str, int] | None] | None,
    ) -> dict[int, tuple[str, int]]:
        local_nodes = {n["id"]: n for n in nodes}
        produced_outputs: dict[int, tuple[str, int]] = {}

        # First expand nested subgraphs so their outputs are known.
        for node in nodes:
            ntype = node.get("type")
            nid = f"{prefix}{node['id']}"
            if ntype in self.subgraphs:
                sg = self.subgraphs[ntype]
                sg_links = normalize_links(sg.get("links") or [])
                sg_inputs = self._subgraph_outer_inputs(
                    node, links, prefix, outer_inputs
                )
                nested_prefix = f"{nid}:"
                nested_outputs = self._ingest_graph(
                    sg.get("nodes") or [],
                    sg_links,
                    nested_prefix,
                    sg_inputs,
                )
                for slot, src in nested_outputs.items():
                    self._outputs[(nid, slot)] = src
            else:
                cloned = copy.deepcopy(node)
                cloned["id"] = nid
                self.nodes[nid] = cloned
                for slot, _out in enumerate(node.get("outputs") or []):
                    self._outputs[(nid, slot)] = (nid, slot)

        for link in links:
            origin_id = link["origin_id"]
            target_id = link["target_id"]
            origin_slot = link["origin_slot"]
            target_slot = link["target_slot"]

            if origin_id == -10:
                if not outer_inputs:
                    continue
                src = outer_inputs.get(origin_slot)
                if not src:
                    continue
                real_origin, real_slot = src
            else:
                real_origin_key = f"{prefix}{origin_id}"
                mapped = self._outputs.get((real_origin_key, origin_slot))
                if mapped:
                    real_origin, real_slot = mapped
                else:
                    real_origin, real_slot = real_origin_key, origin_slot

            if target_id == -20:
                produced_outputs[target_slot] = (real_origin, real_slot)
                continue

            real_target_key = f"{prefix}{target_id}"
            target_node = local_nodes.get(target_id)
            if target_node and target_node.get("type") in self.subgraphs:
                # Record as an input into the subgraph instance; nested ingest
                # already consumed outer_inputs. Keep a link onto the instance
                # so later conversion can ignore the subgraph node itself.
                pass

            if real_target_key not in self.nodes and target_node and target_node.get("type") in self.subgraphs:
                # Target is a subgraph instance; inner ingest already wired
                # outer inputs. Skip emitting a link to the virtual node.
                continue

            if real_target_key not in self.nodes:
                # Target may itself be a nested subgraph instance.
                if (real_target_key, target_slot) in self._outputs or any(
                    k[0] == real_target_key for k in self._outputs
                ):
                    continue

            self.links.append(
                {
                    "id": self._new_link_id(),
                    "origin_id": real_origin,
                    "origin_slot": real_slot,
                    "target_id": real_target_key,
                    "target_slot": target_slot,
                    "type": link.get("type"),
                }
            )
        return produced_outputs

    def _subgraph_outer_inputs(
        self,
        node: dict,
        parent_links: list[dict],
        prefix: str,
        inherited: dict[int, tuple[str, int] | None] | None,
    ) -> dict[int, tuple[str, int] | None]:
        mapping: dict[int, tuple[str, int] | None] = {}
        parent_by_target = {
            (lnk["target_id"], lnk["target_slot"]): lnk for lnk in parent_links
        }
        for slot, inp in enumerate(node.get("inputs") or []):
            link_id = inp.get("link")
            src = None
            if link_id is not None:
                for lnk in parent_links:
                    if lnk["id"] == link_id:
                        origin_id = lnk["origin_id"]
                        origin_slot = lnk["origin_slot"]
                        if origin_id == -10 and inherited:
                            src = inherited.get(origin_slot)
                        else:
                            origin_key = f"{prefix}{origin_id}"
                            src = self._outputs.get((origin_key, origin_slot), (origin_key, origin_slot))
                        break
            mapping[slot] = src
            # Also key by slot even if unused.
            _ = parent_by_target
        return mapping


def apply_bypass(nodes: dict[str, dict], links: list[dict]) -> tuple[dict[str, dict], list[dict]]:
    """Rewrite links through bypassed nodes (mode 4) and drop muted nodes (mode 2)."""
    by_target: dict[tuple[str, int], dict] = {}
    for link in links:
        by_target[(str(link["target_id"]), int(link["target_slot"]))] = link

    def resolve(node_id: str, slot: int, seen: set[tuple[str, int]] | None = None) -> tuple[str, int] | None:
        seen = seen or set()
        key = (str(node_id), int(slot))
        if key in seen:
            return None
        seen.add(key)
        node = nodes.get(str(node_id))
        if node is None:
            return (str(node_id), int(slot))
        mode = node.get("mode", 0)
        if mode == 2:
            return None
        if mode != 4:
            return (str(node_id), int(slot))
        outputs = node.get("outputs") or []
        inputs = node.get("inputs") or []
        if slot >= len(outputs):
            return None
        out_type = outputs[slot].get("type")
        match_idx = None
        for i, inp in enumerate(inputs):
            if inp.get("type") == out_type and inp.get("link") is not None:
                match_idx = i
                break
        if match_idx is None:
            for i, inp in enumerate(inputs):
                if inp.get("link") is not None:
                    match_idx = i
                    break
        if match_idx is None:
            return None
        incoming = by_target.get((str(node_id), match_idx))
        if not incoming:
            # Fall back to input.link lookup against original links.
            link_id = inputs[match_idx].get("link")
            incoming = next((lnk for lnk in links if lnk["id"] == link_id), None)
        if not incoming:
            return None
        return resolve(str(incoming["origin_id"]), int(incoming["origin_slot"]), seen)

    new_links = []
    for link in links:
        target = nodes.get(str(link["target_id"]))
        origin = nodes.get(str(link["origin_id"]))
        if target and target.get("mode", 0) in (2, 4):
            continue
        if origin and origin.get("mode", 0) == 2:
            continue
        resolved = resolve(str(link["origin_id"]), int(link["origin_slot"]))
        if not resolved:
            continue
        new_links.append(
            {
                **link,
                "origin_id": resolved[0],
                "origin_slot": resolved[1],
            }
        )

    kept = {
        nid: node
        for nid, node in nodes.items()
        if node.get("mode", 0) not in (2, 4) and node.get("type") not in FRONTEND
    }
    new_links = [
        lnk
        for lnk in new_links
        if str(lnk["origin_id"]) in kept and str(lnk["target_id"]) in kept
    ]
    return kept, new_links


def convert_workflow(workflow: dict, object_info: dict) -> dict:
    if "nodes" not in workflow:
        # Already API format.
        return workflow

    flattener = Flattener(workflow)
    nodes, links = flattener.flatten()
    nodes, links = apply_bypass(nodes, links)

    incoming: dict[tuple[str, int], dict] = {}
    for link in links:
        incoming[(str(link["target_id"]), int(link["target_slot"]))] = link

    prompt: dict[str, dict] = {}
    for nid, node in nodes.items():
        class_type = node.get("type")
        if class_type in FRONTEND:
            continue
        class_info = object_info.get(class_type)
        widgets = node_widget_map(node, class_info)
        inputs: dict[str, Any] = {}

        node_inputs = node.get("inputs") or []
        for slot, inp in enumerate(node_inputs):
            name = inp.get("name")
            link = incoming.get((str(nid), slot))
            if link:
                inputs[name] = [str(link["origin_id"]), int(link["origin_slot"])]
            elif name in widgets:
                inputs[name] = widgets[name]

        # Add remaining widget values that were not represented as sockets.
        linked_names = set(inputs)
        for name, value in widgets.items():
            if name.startswith("__"):
                continue
            if name not in linked_names:
                inputs[name] = value

        hidden = ((class_info or {}).get("input") or {}).get("hidden") or {}
        props = node.get("properties") or {}
        props_lower = {str(k).lower(): v for k, v in props.items()}
        for hidden_name in hidden:
            if hidden_name in inputs:
                continue
            value = props_lower.get(str(hidden_name).lower())
            if value is None and hidden_name == "LoraLoaderState":
                named = node.get("widgets_values_named") or {}
                value = named.get("loras_ui")
                if value is None and isinstance(node.get("widgets_values"), list) and node["widgets_values"]:
                    value = node["widgets_values"][0]
            if value is None:
                continue
            if isinstance(value, (dict, list)):
                inputs[hidden_name] = json.dumps(value)
            else:
                inputs[hidden_name] = value

        # Drop named-store leftovers that are not real inputs on this class.
        # Autogrow sockets serialize as dotted names such as images.image_0.
        if class_info:
            allowed = set()
            for section in ("required", "optional", "hidden"):
                allowed.update(((class_info.get("input") or {}).get(section) or {}))
            inputs = {
                k: v
                for k, v in inputs.items()
                if k in allowed or any(k.startswith(f"{name}.") for name in allowed)
            }

        prompt[str(nid)] = {"class_type": class_type, "inputs": inputs}
    return prompt


def convert_path(path: Path, object_info: dict) -> dict:
    return convert_workflow(load_json(path), object_info)
