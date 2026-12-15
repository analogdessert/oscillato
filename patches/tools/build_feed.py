#!/usr/bin/env python3
"""Product-neutral static preset feed and pack builder (Protocol v1).

Stdlib only (Python 3.11+). Reads all product identity, factory IDs,
and state-version mappings from --profile or an embedded profile bundle.
"""

import sys

if sys.version_info < (3, 11):
    sys.stderr.write(
        "Error: Python 3.11 or newer is required (found Python %d.%d.%d).\n"
        % (sys.version_info[0], sys.version_info[1], sys.version_info[2])
    )
    sys.exit(2)

import argparse
from dataclasses import dataclass, field
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile
from typing import Any, Callable, Optional
import urllib.error
import urllib.parse
import urllib.request
import uuid
import zipfile
import zlib

# BEGIN_EMBEDDED_PROFILE
EMBEDDED_PROFILE = {'protocol_name': 'oscillato-presets', 'entry_file_name': 'oscillato-presets.json', 'preset_extension': '.oscillato', 'plugin_id': 'oscillato', 'pack_format': 'oscillato-pack', 'product_name': 'Oscillato', 'official_repo_id': '5defaaff-bc73-4816-aab4-8435fee5f5f4', 'pack_licenses': [{'id': 'CC0-1.0', 'label': 'Free to use (CC0 1.0)', 'default_text': 'Creative Commons Zero v1.0 Universal (CC0-1.0). You may copy, modify, distribute, and use these presets in commercial and non-commercial work without asking permission or giving credit.'}, {'id': 'CC-BY-4.0', 'label': 'Credit required (CC BY 4.0)', 'default_text': 'Creative Commons Attribution 4.0 International (CC-BY-4.0). You may share and adapt these presets for any purpose, including commercially, provided you give appropriate credit to the author.'}, {'id': 'personal-no-resale', 'label': 'Personal use, no resale', 'default_text': 'Personal and commercial music production use permitted for the original recipient. You may use these presets in your recordings and performances, but you may not redistribute, repackage, or resell the preset files themselves.'}, {'id': 'custom', 'label': 'Custom text', 'default_text': ''}]}
EMBEDDED_FACTORY_IDS = ['0217e17f-29de-461c-9ccf-265d612574e8', '027ca8c5-270f-4206-9086-df41fb41fccb', '03b5a6ea-0658-579b-906b-47d6abbdcbd0', '079c9986-50f4-55ed-ba9a-56089080622a', '08e7aec3-3c76-510d-a7b4-e40ca696a3d7', '090735ff-b91d-5c7d-ae81-98f513a95b9b', '0c4121ac-6908-5df2-95d1-af367405a65a', '0ce8f41c-910c-5843-b031-10ed38040287', '17825808-87c8-559d-97f7-57069e582e10', '188b4899-a3b7-5a3e-9b84-f59a29e31cad', '1e8549c3-b411-5151-8465-d0972e231cc4', '25452caf-d207-586a-a64f-aa1e979708a0', '3623cc79-5255-5bcb-a893-cb55e34230e8', '3b2802be-8354-5421-a16c-255755fbe9ec', '3c302814-fb8a-4c29-9769-c95e912a42dc', '3dfe1e93-80f3-5110-96ee-b5106bfe5986', '4183213c-7fb3-450d-a998-1453780b5b12', '4302731b-73d8-549c-9daa-b37a79838cf6', '45210a60-b585-4dc3-b459-a585b84382e2', '4c81a955-23bb-5d74-8eaa-ae26d28e5dfc', '4d9abbd5-6007-5d6a-8735-411bc8bf8baa', '4fc40a1c-775c-4f62-971f-389d8f6116ac', '51314da8-891a-5372-98a9-d026589e0184', '52bd139a-e4a9-530f-970a-05dc9cff4195', '53f10cfc-c25f-4023-b7c4-c3977123f42e', '587bad80-4611-4987-817f-e484488c7024', '59a41497-077a-4c03-ab3e-ac69499b1629', '5c47aba4-53a1-5ebe-a3e6-8ed6668818ac', '5cb9e3c8-f7ee-5c80-8a22-7993b6ace0d4', '6101794b-3516-55f6-a67d-9c074f00f64a', '6d2354f9-6856-4d0d-abb5-d15605ac6663', '705993f8-35c9-546d-857c-ced9dbe3293c', '71eb3825-b3e4-4e6e-a1cd-9bd11ae5c27a', '74fecfae-c551-5500-a47f-6ba3689394ac', '7a0880a2-272c-528c-9dec-f47ee4c24641', '7a5bfae7-f0f6-5499-bb78-351989b19d84', '7a8d0ddd-a1ae-420e-b50e-83b5f5a116f9', '7ce2fdf0-8c21-4e47-9d33-868ccbb6155f', '7d624671-c971-5b4f-8d1b-daaef182a023', '7e2e6c64-4357-5fee-b78f-2c65f5bdbf80', '7e8e7dfd-d1a9-5fad-888e-0628f6a456c0', '845e8b27-0ea2-5b93-9d57-16b1c03e76f6', '95bc0ac4-0ca9-557b-8058-4f4cf0819630', '961de919-a4ae-5047-a530-840376918590', '989b023c-0937-587a-83e6-72db13d8e046', '9cce5084-e529-55b2-85af-b5fc9d282ac2', '9e84a7d3-529c-56e9-bc32-d921ffb03d22', '9f7f7905-b88d-574a-968e-3b5d72119ff2', 'a036bd83-6216-51e1-8a11-3eb674f830a8', 'a1e5f263-7ee5-58db-b14e-1a89bb640136', 'a2d5f15f-d20e-5b60-bdb8-aa3b30fd6612', 'a9fa2854-faa7-4dbc-bf4e-c5d31d1f6a19', 'acceee8c-0a50-57f7-bf27-dffe55c687dd', 'b132fec0-d08d-5c3c-b12c-e72427c33d8d', 'b4275d89-a404-5f71-8314-5843baa55ee5', 'b56ecf7c-41cf-4ba2-b977-50d3ab26d62e', 'b5d10a86-4c35-5b4a-8a66-95f4d8d6b0a2', 'b9f7664f-4f94-5943-bcdf-bd112e1876cd', 'bab1e282-9e49-5f95-a251-25da621b5a4f', 'be044fec-b0a3-56bd-9722-dd6800460805', 'c0e18c24-e24a-5247-980b-51a319ae6342', 'c210e294-fdeb-5290-8a08-57eefbd95f3b', 'c3e6afe2-05a0-5cce-93aa-232c5d7bfca1', 'c5529ba7-487d-4546-9e9c-496724707c95', 'c7e6189c-0f1e-5f17-8cdf-27c36b16acf2', 'c95898f4-4fc8-5da3-97ce-91ad0a7417bf', 'cb4e5798-ddb1-5ec9-a3ba-a4ecfd57fe44', 'cdb30832-c656-517e-b039-fd88674c0bbd', 'd073ddc5-3138-5d85-825f-621ebb3f52c3', 'd213fc26-c758-53ce-8af8-0d7dc1d3ff28', 'da4871db-cb3a-441a-94f9-8a2a74c9c7c3', 'da54715d-e002-5816-afd7-205acf947c50', 'e0a8361a-9324-5455-9b6a-04b677d804c8', 'e2569458-3c26-4ddc-8f51-566a1fd9ff8f', 'eb8189f7-6fe1-5824-affb-7492fd20c7c1', 'ed5639e6-de56-573f-ad88-6fcd3121eca1', 'eff2de38-b9ee-59fe-b82f-648638b15b92', 'f5c69406-8d64-498f-9c4b-c7c13ab4e73a', 'f5d1959a-9516-4c55-b9f5-430e669f32d7', 'f9af7795-d92d-5b76-aac7-eaf30bdd8636', 'fdd8e39d-640f-5a3d-886d-72205bc9a95e']
EMBEDDED_STATE_VERSIONS = {'89': '1.0.0', '90': '1.0.0', '91': '1.0.0', '92': '1.0.2', '93': '1.0.4', '94': '1.1.6', '95': '1.1.6', '96': '1.1.6', '97': '1.1.6', '98': '1.1.6', '99': '1.1.6', '100': '1.1.6', '101': '1.1.6', '102': '1.1.6', '103': '1.1.7', '104': '1.2.0', '105': '1.2.0', '106': '1.2.0', '107': '1.2.0', '108': '1.2.0', '109': '1.2.0', '110': '1.2.0', '111': '1.2.0', '112': '1.2.0', '113': '1.2.0', '114': '1.2.0', '115': '1.2.0', '116': '1.2.0', '117': '1.2.0', '118': '1.2.0', '119': '1.2.0', '120': '1.2.0', '121': '1.2.0'}
# END_EMBEDDED_PROFILE

# Normative Protocol v1 and R32 constants (matching PROTOCOL.md and SourceProtocol.h).
MAX_ENTRY_BYTES = 64 * 1024
MAX_CATALOG_BYTES = 8 * 1024 * 1024
MAX_OBJECT_BYTES = 8 * 1024 * 1024
MAX_PACK_JSON_BYTES = 1 * 1024 * 1024
MAX_PACK_PRESET_BYTES = 16 * 1024 * 1024
MAX_NOTES_FILE_BYTES = 64 * 1024
MAX_ZIP_ENTRIES = 5000
MAX_ZIP_TOTAL_BYTES = 512 * 1024 * 1024
MAX_ZIP_RATIO = 100
MAX_SAFE_INT = (1 << 53) - 1
MAX_INT32 = (1 << 31) - 1
MAX_PROTOCOL_JSON_DEPTH = 16
MAX_ENVELOPE_JSON_DEPTH = 64
MAX_BANKS = 200
MAX_PATCHES = 5000
MAX_REVISIONS_PER_PATCH = 20
MAX_AUTHORS_PER_REVISION = 8
MAX_TAGS_PER_PATCH = 16
MAX_SHORT_TEXT_CP = 120
MAX_TAG_CP = 40
MAX_NOTES_CP = 2000
MAX_LICENSE_TEXT_BYTES = 16 * 1024
MAX_URL_CP = 2048

FIXED_ZIP_DOS_TIME = (2020, 1, 1, 0, 0, 0)
ZIP_UNIX_SYSTEM = 3
ZIP_UNIX_REG_ATTR = 0o100644 << 16

UUID_LOWER_RE = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$"
)
SHA256_LOWER_RE = re.compile(r"^[0-9a-f]{64}$")
CATALOG_FILE_RE = re.compile(r"^([1-9][0-9]*)\.json$")
SEMVER_RE = re.compile(r"^[0-9]+\.[0-9]+(\.[0-9]+)?$")

WINDOWS_RESERVED_NAMES = frozenset(
    {
        "con",
        "prn",
        "aux",
        "nul",
        "com1",
        "com2",
        "com3",
        "com4",
        "com5",
        "com6",
        "com7",
        "com8",
        "com9",
        "lpt1",
        "lpt2",
        "lpt3",
        "lpt4",
        "lpt5",
        "lpt6",
        "lpt7",
        "lpt8",
        "lpt9",
    }
)

IGNORED_OS_FILES = frozenset({".ds_store", "thumbs.db", "desktop.ini"})


class BuildFeedError(Exception):
    """Raised on validation, producer, or packaging failure."""

    def __init__(self, message: str, error_code: Optional[str] = None) -> None:
        super().__init__(message)
        self.error_code = error_code


class _JsonParseFailure(Exception):
    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


@dataclass(frozen=True)
class ProfileBundle:
    profile: dict[str, Any]
    factory_ids: frozenset[str] = field(default_factory=frozenset)
    state_versions: dict[str, str] = field(default_factory=dict)


@dataclass
class BuildResult:
    sequence: int
    pack_version: int
    catalog_changed: bool
    pack_inputs_changed: bool
    reused_catalog: bool
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Feed-text, UUID, path, and strict bounded JSON primitives
# ---------------------------------------------------------------------------


def is_canonical_lower_uuid(value: Any) -> bool:
    return isinstance(value, str) and bool(UUID_LOWER_RE.match(value))


def is_lower_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(SHA256_LOWER_RE.match(value))


def normalize_multiline_text(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _is_forbidden_code_point(cp: int, allow_newline: bool) -> bool:
    if cp == 0x0A:
        return not allow_newline
    if cp <= 0x1F:
        return True
    if 0x7F <= cp <= 0x9F:
        return True
    if cp in (0x061C, 0x200E, 0x200F):
        return True
    if 0x202A <= cp <= 0x202E:
        return True
    if 0x2066 <= cp <= 0x2069:
        return True
    return False


def check_feed_string(
    value: str,
    max_len: int,
    *,
    allow_newline: bool = False,
    allow_empty: bool = False,
    max_is_bytes: bool = False,
    field_name: str = "field",
) -> tuple[Optional[str], str]:
    for ch in value:
        if _is_forbidden_code_point(ord(ch), allow_newline):
            return ("BadValue", f"Forbidden control or bidi character in {field_name}")
    if not allow_empty and len(value) == 0:
        return ("BadValue", f"Empty required string in {field_name}")
    measured = len(value.encode("utf-8")) if max_is_bytes else len(value)
    if measured > max_len:
        return ("LimitExceeded", f"Length limit exceeded in {field_name}")
    return (None, "")


def is_valid_feed_text(
    value: str,
    max_len: int,
    *,
    allow_newline: bool = False,
    allow_empty: bool = True,
    max_is_bytes: bool = False,
) -> bool:
    err, _ = check_feed_string(
        value,
        max_len,
        allow_newline=allow_newline,
        allow_empty=allow_empty,
        max_is_bytes=max_is_bytes,
    )
    return err is None


def is_safe_path_segment(seg: str) -> bool:
    if not seg or seg in (".", ".."):
        return False
    if "/" in seg or "\\" in seg or "\x00" in seg:
        return False
    if seg.endswith(".") or seg.endswith(" "):
        return False
    if ":" in seg:
        return False
    stem = seg.split(".", 1)[0].lower()
    if stem in WINDOWS_RESERVED_NAMES:
        return False
    return is_valid_feed_text(seg, MAX_SHORT_TEXT_CP, allow_newline=False, allow_empty=False)


def _check_json_nesting_depth(text: str, max_depth: int) -> None:
    """Iterative nesting depth scan over JSON text (immune to RecursionError)."""
    depth = 0
    in_string = False
    escaped = False
    for ch in text:
        if in_string:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_string = False
        else:
            if ch == '"':
                in_string = True
            elif ch == "{" or ch == "[":
                depth += 1
                if depth > max_depth:
                    raise _JsonParseFailure("TooDeep", "JSON nesting depth exceeded")
            elif ch == "}" or ch == "]":
                depth -= 1


def _measure_parsed_depth(obj: Any, max_depth: int) -> None:
    stack: list[tuple[Any, int]] = [(obj, 1 if isinstance(obj, (dict, list)) else 0)]
    while stack:
        cur, d = stack.pop()
        if d > max_depth:
            raise _JsonParseFailure("TooDeep", "JSON nesting depth exceeded")
        if isinstance(cur, dict):
            for v in cur.values():
                if isinstance(v, (dict, list)):
                    stack.append((v, d + 1))
        elif isinstance(cur, list):
            for v in cur:
                if isinstance(v, (dict, list)):
                    stack.append((v, d + 1))


def parse_bounded_json(
    raw_bytes: bytes, max_bytes: int, max_depth: int = MAX_PROTOCOL_JSON_DEPTH
) -> tuple[Optional[str], Any, str]:
    if len(raw_bytes) > max_bytes:
        return ("TooLarge", None, "Document exceeds byte cap")
    if not raw_bytes:
        return ("NotJson", None, "Empty input")
    try:
        text = raw_bytes.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        return ("NotJson", None, "Invalid UTF-8 input")
    if text.startswith("\ufeff"):
        return ("NotJson", None, "UTF-8 BOM is forbidden")

    def _reject_constant(token: str) -> Any:
        raise _JsonParseFailure("NotJson", f"Non-standard JSON constant: {token}")

    def _no_dup_pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        out: dict[str, Any] = {}
        for k, v in pairs:
            if k in out:
                raise _JsonParseFailure("DuplicateKey", f"Duplicate JSON key: {k}")
            out[k] = v
        return out

    # Pre-check depth only after verifying valid syntax or catching excessive recursion.
    # For valid deep inputs (> max_depth), match BoundedSaxHandler by reporting TooDeep.
    too_deep_seen = False
    try:
        _check_json_nesting_depth(text, max_depth)
    except _JsonParseFailure:
        too_deep_seen = True

    try:
        if too_deep_seen:
            # Verify whether the prefix/document is actually valid JSON up to TooDeep.
            # If the document parses (or hits RecursionError because of deep valid nesting),
            # report TooDeep; if it has a syntax error before/elsewhere, report NotJson.
            try:
                json.loads(
                    text,
                    object_pairs_hook=_no_dup_pairs,
                    parse_constant=_reject_constant,
                )
            except RecursionError:
                return ("TooDeep", None, "JSON nesting depth exceeded")
            except _JsonParseFailure as exc:
                # TooDeep fires before DuplicateKey at depth > max_depth.
                if exc.code == "DuplicateKey":
                    return ("TooDeep", None, "JSON nesting depth exceeded")
                return (exc.code, None, exc.detail)
            except json.JSONDecodeError as exc:
                return ("NotJson", None, str(exc))
            return ("TooDeep", None, "JSON nesting depth exceeded")

        parsed = json.loads(
            text,
            object_pairs_hook=_no_dup_pairs,
            parse_constant=_reject_constant,
        )
        _measure_parsed_depth(parsed, max_depth)
        return (None, parsed, "")
    except RecursionError:
        return ("TooDeep", None, "JSON nesting depth exceeded")
    except _JsonParseFailure as exc:
        return (exc.code, None, exc.detail)
    except json.JSONDecodeError as exc:
        return ("NotJson", None, str(exc))


def _extract_uint_in_range(
    obj: dict[str, Any], key: str, min_val: int, max_val: int
) -> tuple[Optional[str], Optional[int], str]:
    if key not in obj:
        return ("MissingField", None, f"Missing field: {key}")
    v = obj[key]
    if isinstance(v, bool):
        return ("BadType", None, f"Expected integer for {key}")
    if isinstance(v, float):
        return ("BadValue", None, f"Non-integer number for {key}")
    if not isinstance(v, int):
        return ("BadType", None, f"Expected integer for {key}")
    if v < min_val or v > max_val:
        return ("BadValue", None, f"Out-of-range value for {key}")
    return (None, v, "")


def _extract_required_string(
    obj: dict[str, Any],
    key: str,
    max_len: int,
    *,
    allow_newline: bool = False,
    allow_empty: bool = False,
    max_is_bytes: bool = False,
) -> tuple[Optional[str], Optional[str], str]:
    if key not in obj:
        return ("MissingField", None, f"Missing field: {key}")
    v = obj[key]
    if not isinstance(v, str):
        return ("BadType", None, f"Expected string for {key}")
    err, detail = check_feed_string(
        v,
        max_len,
        allow_newline=allow_newline,
        allow_empty=allow_empty,
        max_is_bytes=max_is_bytes,
        field_name=key,
    )
    if err is not None:
        return (err, None, detail)
    return (None, v, "")


def _extract_optional_string(
    obj: dict[str, Any],
    key: str,
    max_len: int,
    *,
    allow_newline: bool = False,
    max_is_bytes: bool = False,
) -> tuple[Optional[str], str, str]:
    if key not in obj:
        return (None, "", "")
    v = obj[key]
    if not isinstance(v, str):
        return ("BadType", "", f"Expected string for {key}")
    err, detail = check_feed_string(
        v,
        max_len,
        allow_newline=allow_newline,
        allow_empty=True,
        max_is_bytes=max_is_bytes,
        field_name=key,
    )
    if err is not None:
        return (err, "", detail)
    return (None, v, "")


def _parse_tags_array(val: Any) -> tuple[Optional[str], list[str], str]:
    if not isinstance(val, list):
        return ("BadType", [], "tags must be an array")
    if len(val) > MAX_TAGS_PER_PATCH:
        return ("LimitExceeded", [], "Too many tags")
    out: list[str] = []
    for item in val:
        if not isinstance(item, str):
            return ("BadType", [], "Tag must be string")
        err, detail = check_feed_string(
            item, MAX_TAG_CP, allow_newline=False, allow_empty=False, field_name="tags[]"
        )
        if err is not None:
            return (err, [], detail)
        out.append(item)
    return (None, out, "")


def _parse_protocol_header(
    doc: Any, profile: dict[str, Any]
) -> tuple[Optional[str], Optional[str], str]:
    if not isinstance(doc, dict):
        return ("BadType", None, "Root JSON value must be an object")
    if "protocol" not in doc:
        return ("MissingField", None, "Missing protocol")
    if not isinstance(doc["protocol"], str):
        return ("BadType", None, "protocol must be string")
    if doc["protocol"] != profile["protocol_name"]:
        return ("WrongProtocol", None, "Unexpected protocol name")

    if "protocol_version" not in doc:
        return ("MissingField", None, "Missing protocol_version")
    ver = doc["protocol_version"]
    if isinstance(ver, bool):
        return ("BadType", None, "protocol_version must be integer")
    if isinstance(ver, float):
        return ("BadValue", None, "protocol_version must be integer")
    if not isinstance(ver, int):
        return ("BadType", None, "protocol_version must be integer")
    if ver < 1:
        return ("BadValue", None, "protocol_version must be >= 1")
    if ver != 1:
        return ("NeedsNewerApp", None, "Unsupported protocol_version")

    if "repository_id" not in doc:
        return ("MissingField", None, "Missing repository_id")
    repo_id = doc["repository_id"]
    if not isinstance(repo_id, str):
        return ("BadType", None, "repository_id must be string")
    if not is_canonical_lower_uuid(repo_id):
        return ("BadValue", None, "Invalid repository_id")
    return (None, repo_id, "")


def _parse_object_ref(obj: Any) -> tuple[Optional[str], Optional[dict[str, Any]], str]:
    if not isinstance(obj, dict):
        return ("BadType", None, "object must be an object")
    if "sha256" not in obj:
        return ("MissingField", None, "Missing sha256")
    sha = obj["sha256"]
    if not isinstance(sha, str):
        return ("BadType", None, "sha256 must be string")
    if not is_lower_sha256(sha):
        return ("BadValue", None, "Invalid sha256")
    err, byte_len, detail = _extract_uint_in_range(obj, "bytes", 1, MAX_OBJECT_BYTES)
    if err is not None:
        return (err, None, detail)
    return (None, {"sha256": sha, "bytes": byte_len}, "")


def parse_entry_bytes(
    raw_bytes: bytes, profile: dict[str, Any]
) -> tuple[Optional[str], Optional[dict[str, Any]], str]:
    err, doc, detail = parse_bounded_json(raw_bytes, MAX_ENTRY_BYTES, MAX_PROTOCOL_JSON_DEPTH)
    if err is not None:
        return (err, None, detail)

    err, _, detail = _parse_protocol_header(doc, profile)
    if err is not None:
        return (err, None, detail)

    if "publisher" not in doc:
        return ("MissingField", None, "Missing publisher")
    pub = doc["publisher"]
    if not isinstance(pub, dict):
        return ("BadType", None, "publisher must be object")
    err, _, detail = _extract_required_string(pub, "name", MAX_SHORT_TEXT_CP)
    if err is not None:
        return (err, None, detail)
    err, _, detail = _extract_optional_string(pub, "website", MAX_URL_CP)
    if err is not None:
        return (err, None, detail)

    if "catalog" not in doc:
        return ("MissingField", None, "Missing catalog")
    cat = doc["catalog"]
    if not isinstance(cat, dict):
        return ("BadType", None, "catalog must be object")
    err, seq, detail = _extract_uint_in_range(cat, "sequence", 1, MAX_SAFE_INT)
    if err is not None:
        return (err, None, detail)
    err, _, detail = _parse_object_ref(cat)
    if err is not None:
        return (err, None, detail)
    if "path" not in cat:
        return ("MissingField", None, "Missing catalog.path")
    cat_path = cat["path"]
    if not isinstance(cat_path, str):
        return ("BadType", None, "catalog.path must be string")
    expected_path = f"catalogs/{seq}.json"
    if cat_path != expected_path:
        return ("BadPath", None, "catalog.path must equal catalogs/<sequence>.json")

    return (None, doc, "")


def parse_catalog_bytes(
    raw_bytes: bytes, profile: dict[str, Any]
) -> tuple[Optional[str], Optional[dict[str, Any]], str]:
    err, doc, detail = parse_bounded_json(raw_bytes, MAX_CATALOG_BYTES, MAX_PROTOCOL_JSON_DEPTH)
    if err is not None:
        return (err, None, detail)

    err, _, detail = _parse_protocol_header(doc, profile)
    if err is not None:
        return (err, None, detail)

    err, _, detail = _extract_uint_in_range(doc, "catalog_sequence", 1, MAX_SAFE_INT)
    if err is not None:
        return (err, None, detail)

    err, _, detail = _extract_required_string(doc, "published_at", MAX_SHORT_TEXT_CP)
    if err is not None:
        return (err, None, detail)

    if "publisher" not in doc:
        return ("MissingField", None, "Missing publisher")
    pub = doc["publisher"]
    if not isinstance(pub, dict):
        return ("BadType", None, "publisher must be object")
    err, _, detail = _extract_required_string(pub, "name", MAX_SHORT_TEXT_CP)
    if err is not None:
        return (err, None, detail)
    err, _, detail = _extract_optional_string(pub, "website", MAX_URL_CP)
    if err is not None:
        return (err, None, detail)

    if "banks" not in doc:
        return ("MissingField", None, "Missing banks")
    banks = doc["banks"]
    if not isinstance(banks, list):
        return ("BadType", None, "banks must be array")
    if len(banks) > MAX_BANKS:
        return ("LimitExceeded", None, "Too many banks")
    bank_id_set: set[str] = set()
    for b in banks:
        if not isinstance(b, dict):
            return ("BadType", None, "Bank must be object")
        err, bid, detail = _extract_required_string(b, "id", MAX_SHORT_TEXT_CP)
        if err is not None:
            return (err, None, detail)
        err, _, detail = _extract_required_string(b, "name", MAX_SHORT_TEXT_CP)
        if err is not None:
            return (err, None, detail)
        err, _, detail = _extract_optional_string(
            b, "description", MAX_NOTES_CP, allow_newline=True
        )
        if err is not None:
            return (err, None, detail)
        assert bid is not None
        if bid in bank_id_set:
            return ("BadValue", None, f"Duplicate bank id: {bid}")
        bank_id_set.add(bid)

    if "patches" not in doc:
        return ("MissingField", None, "Missing patches")
    patches = doc["patches"]
    if not isinstance(patches, list):
        return ("BadType", None, "patches must be array")
    if len(patches) > MAX_PATCHES:
        return ("LimitExceeded", None, "Too many patches")

    patch_id_set: set[str] = set()
    for p in patches:
        if not isinstance(p, dict):
            return ("BadType", None, "Patch must be object")
        if "id" not in p:
            return ("MissingField", None, "Missing patch id")
        pid = p["id"]
        if not isinstance(pid, str):
            return ("BadType", None, "Patch id must be string")
        if not is_canonical_lower_uuid(pid):
            return ("BadValue", None, "Invalid patch id")
        if pid in patch_id_set:
            return ("BadValue", None, f"Duplicate patch id: {pid}")
        patch_id_set.add(pid)

        err, _, detail = _extract_required_string(p, "name", MAX_SHORT_TEXT_CP)
        if err is not None:
            return (err, None, detail)
        err, _, detail = _extract_required_string(
            p, "category", MAX_SHORT_TEXT_CP, allow_empty=True
        )
        if err is not None:
            return (err, None, detail)
        err, _, detail = _extract_optional_string(
            p, "notes", MAX_NOTES_CP, allow_newline=True
        )
        if err is not None:
            return (err, None, detail)
        if "withdrawn" in p and not isinstance(p["withdrawn"], bool):
            return ("BadType", None, "withdrawn must be boolean")

        if "bank_ids" not in p:
            return ("MissingField", None, "Missing bank_ids")
        bank_ids = p["bank_ids"]
        if not isinstance(bank_ids, list):
            return ("BadType", None, "bank_ids must be array")
        if len(bank_ids) > MAX_BANKS:
            return ("LimitExceeded", None, "Too many bank_ids on patch")
        seen_pb: set[str] = set()
        for bid in bank_ids:
            if not isinstance(bid, str):
                return ("BadType", None, "bank_ids element must be string")
            if bid not in bank_id_set:
                return ("BadValue", None, f"Unknown bank reference: {bid}")
            if bid in seen_pb:
                return ("BadValue", None, f"Duplicate bank_id on patch: {bid}")
            seen_pb.add(bid)

        if "tags" not in p:
            return ("MissingField", None, "Missing tags")
        err, _, detail = _parse_tags_array(p["tags"])
        if err is not None:
            return (err, None, detail)

        if "revisions" not in p:
            return ("MissingField", None, "Missing revisions")
        revs = p["revisions"]
        if not isinstance(revs, list):
            return ("BadType", None, "revisions must be array")
        if not revs:
            return ("BadValue", None, "revisions cannot be empty")
        if len(revs) > MAX_REVISIONS_PER_PATCH:
            return ("LimitExceeded", None, "Too many revisions on patch")

        seen_revs: set[int] = set()
        for r in revs:
            if not isinstance(r, dict):
                return ("BadType", None, "Revision must be object")
            err, rev_num, detail = _extract_uint_in_range(r, "revision", 1, MAX_INT32)
            if err is not None:
                return (err, None, detail)
            assert rev_num is not None
            if rev_num in seen_revs:
                return ("BadValue", None, "Duplicate revision number")
            seen_revs.add(rev_num)

            if "authors" not in r:
                return ("MissingField", None, "Missing authors")
            authors = r["authors"]
            if not isinstance(authors, list):
                return ("BadType", None, "authors must be array")
            if not authors:
                return ("BadValue", None, "authors cannot be empty")
            if len(authors) > MAX_AUTHORS_PER_REVISION:
                return ("LimitExceeded", None, "Too many authors")
            for a in authors:
                if not isinstance(a, dict):
                    return ("BadType", None, "Author must be object")
                err, _, detail = _extract_required_string(a, "name", MAX_SHORT_TEXT_CP)
                if err is not None:
                    return (err, None, detail)

            err, _, detail = _extract_required_string(r, "created_with", MAX_SHORT_TEXT_CP)
            if err is not None:
                return (err, None, detail)
            err, _, detail = _extract_optional_string(r, "original_source", MAX_URL_CP)
            if err is not None:
                return (err, None, detail)

            if "requires" not in r:
                return ("MissingField", None, "Missing requires")
            req = r["requires"]
            if not isinstance(req, dict):
                return ("BadType", None, "requires must be object")
            err, _, detail = _extract_required_string(req, "min_app", MAX_SHORT_TEXT_CP)
            if err is not None:
                return (err, None, detail)
            err, _, detail = _extract_uint_in_range(req, "state_version", 1, MAX_INT32)
            if err is not None:
                return (err, None, detail)

            if "object" not in r:
                return ("MissingField", None, "Missing object")
            err, _, detail = _parse_object_ref(r["object"])
            if err is not None:
                return (err, None, detail)

            if "license" not in r:
                return ("MissingField", None, "Missing license")
            lic = r["license"]
            if not isinstance(lic, dict):
                return ("BadType", None, "license must be object")
            err, _, detail = _extract_required_string(lic, "id", MAX_SHORT_TEXT_CP)
            if err is not None:
                return (err, None, detail)
            err, _, detail = _extract_required_string(
                lic,
                "text",
                MAX_LICENSE_TEXT_BYTES,
                allow_newline=True,
                allow_empty=True,
                max_is_bytes=True,
            )
            if err is not None:
                return (err, None, detail)

            if "revision_notes" in r:
                rn = r["revision_notes"]
                if not isinstance(rn, str):
                    return ("BadType", None, "revision_notes must be string")
                err, detail = check_feed_string(
                    rn,
                    MAX_NOTES_CP,
                    allow_newline=True,
                    allow_empty=True,
                    field_name="revision_notes",
                )
                if err is not None:
                    return (err, None, detail)

            if "name" in r:
                err, _, detail = _extract_required_string(r, "name", MAX_SHORT_TEXT_CP)
                if err is not None:
                    return (err, None, detail)
            if "category" in r:
                err, _, detail = _extract_required_string(
                    r, "category", MAX_SHORT_TEXT_CP, allow_empty=True
                )
                if err is not None:
                    return (err, None, detail)
            if "tags" in r:
                err, _, detail = _parse_tags_array(r["tags"])
                if err is not None:
                    return (err, None, detail)

    return (None, doc, "")


def validate_document_bytes(
    raw_bytes: bytes, doc_type: str, bundle: ProfileBundle
) -> tuple[Optional[str], str]:
    if doc_type == "entry":
        err, _, detail = parse_entry_bytes(raw_bytes, bundle.profile)
        return (err, detail)
    if doc_type == "catalog":
        err, _, detail = parse_catalog_bytes(raw_bytes, bundle.profile)
        return (err, detail)
    raise BuildFeedError(f"Unknown doc_type: {doc_type}")


# ---------------------------------------------------------------------------
# Profile loading, embedding, and C++ header emission
# ---------------------------------------------------------------------------


def _validate_profile_dict(profile: Any) -> dict[str, Any]:
    if not isinstance(profile, dict):
        raise BuildFeedError("profile.json root must be a JSON object")
    required_str_keys = (
        "protocol_name",
        "entry_file_name",
        "preset_extension",
        "plugin_id",
        "pack_format",
        "official_repo_id",
    )
    for key in required_str_keys:
        val = profile.get(key)
        if not isinstance(val, str) or not val:
            raise BuildFeedError(f"profile.json missing or invalid string field '{key}'")
        err, detail = check_feed_string(val, MAX_SHORT_TEXT_CP, field_name=f"profile.{key}")
        if err is not None:
            raise BuildFeedError(detail, err)

    if not is_safe_path_segment(profile["entry_file_name"]):
        raise BuildFeedError("profile.entry_file_name must be a safe file name")
    if not profile["preset_extension"].startswith(".") or len(profile["preset_extension"]) < 2:
        raise BuildFeedError("profile.preset_extension must start with '.'")
    if not is_canonical_lower_uuid(profile["official_repo_id"]):
        raise BuildFeedError("profile.official_repo_id must be a canonical lowercase UUID")

    product_name = profile.get("product_name", profile["plugin_id"])
    if not isinstance(product_name, str) or not product_name:
        raise BuildFeedError("profile.product_name must be a non-empty string")
    err, detail = check_feed_string(product_name, MAX_SHORT_TEXT_CP, field_name="profile.product_name")
    if err is not None:
        raise BuildFeedError(detail, err)

    licenses = profile.get("pack_licenses")
    if not isinstance(licenses, list) or not licenses:
        raise BuildFeedError("profile.pack_licenses must be a non-empty array")
    seen_lic_ids: set[str] = set()
    norm_licenses: list[dict[str, str]] = []
    for lic in licenses:
        if not isinstance(lic, dict):
            raise BuildFeedError("Each entry in profile.pack_licenses must be an object")
        lid = lic.get("id")
        label = lic.get("label")
        default_text = lic.get("default_text", "")
        if not isinstance(lid, str) or not lid:
            raise BuildFeedError("pack_licenses[].id must be a non-empty string")
        if not isinstance(label, str) or not label:
            raise BuildFeedError("pack_licenses[].label must be a non-empty string")
        if not isinstance(default_text, str):
            raise BuildFeedError("pack_licenses[].default_text must be a string")
        default_text = normalize_multiline_text(default_text)
        for field_n, txt, limit, nl, allow_e, is_b in (
            ("pack_licenses[].id", lid, MAX_SHORT_TEXT_CP, False, False, False),
            ("pack_licenses[].label", label, MAX_SHORT_TEXT_CP, False, False, False),
            ("pack_licenses[].default_text", default_text, MAX_LICENSE_TEXT_BYTES, True, True, True),
        ):
            err, detail = check_feed_string(
                txt, limit, allow_newline=nl, allow_empty=allow_e, max_is_bytes=is_b, field_name=field_n
            )
            if err is not None:
                raise BuildFeedError(detail, err)
        if lid in seen_lic_ids:
            raise BuildFeedError(f"Duplicate license id in profile.pack_licenses: {lid}")
        seen_lic_ids.add(lid)
        norm_licenses.append({"id": lid, "label": label, "default_text": default_text})

    out = dict(profile)
    out["product_name"] = product_name
    out["pack_licenses"] = norm_licenses
    return out


def _parse_factory_ids_text(text: str) -> list[str]:
    ids: list[str] = []
    for lineno, raw in enumerate(text.splitlines(), start=1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if not is_canonical_lower_uuid(line):
            raise BuildFeedError(f"factory-ids.txt line {lineno}: invalid lowercase UUID '{line}'")
        ids.append(line)
    return sorted(set(ids))


def _validate_state_versions(data: Any) -> dict[str, str]:
    if not isinstance(data, dict) or not data:
        raise BuildFeedError("state-versions.json must be a non-empty object")
    out: dict[str, str] = {}
    for k, v in data.items():
        if not isinstance(k, str) or not k.isdigit():
            raise BuildFeedError(f"state-versions.json invalid key: {k!r}")
        ki = int(k)
        if ki < 1 or ki > MAX_INT32:
            raise BuildFeedError(f"state-versions.json key out of range: {k}")
        if not isinstance(v, str) or not SEMVER_RE.match(v):
            raise BuildFeedError(f"state-versions.json invalid semver for {k}: {v!r}")
        out[str(ki)] = v
    return out


def load_profile_bundle(profile_path: Optional[Path] = None) -> ProfileBundle:
    if profile_path is None:
        if EMBEDDED_PROFILE is None:
            raise BuildFeedError(
                "No embedded profile found; pass --profile <path/to/profile.json>."
            )
        prof = _validate_profile_dict(EMBEDDED_PROFILE)
        fids = frozenset(EMBEDDED_FACTORY_IDS or [])
        svs = _validate_state_versions(EMBEDDED_STATE_VERSIONS) if EMBEDDED_STATE_VERSIONS else {}
        return ProfileBundle(profile=prof, factory_ids=fids, state_versions=svs)

    p = Path(profile_path)
    if p.is_dir():
        pdir = p
        pfile = pdir / "profile.json"
    else:
        pfile = p
        pdir = p.parent

    if not pfile.is_file():
        raise BuildFeedError(f"Profile file not found: {pfile}")

    err, raw_prof, detail = parse_bounded_json(pfile.read_bytes(), MAX_PACK_JSON_BYTES)
    if err is not None:
        raise BuildFeedError(f"Invalid profile.json ({err}): {detail}", err)
    prof = _validate_profile_dict(raw_prof)

    fids: frozenset[str] = frozenset()
    fid_path = pdir / "factory-ids.txt"
    if fid_path.is_file():
        fids = frozenset(_parse_factory_ids_text(fid_path.read_text(encoding="utf-8")))

    svs: dict[str, str] = {}
    sv_path = pdir / "state-versions.json"
    if sv_path.is_file():
        err, raw_sv, detail = parse_bounded_json(sv_path.read_bytes(), MAX_PACK_JSON_BYTES)
        if err is not None:
            raise BuildFeedError(f"Invalid state-versions.json ({err}): {detail}", err)
        svs = _validate_state_versions(raw_sv)

    return ProfileBundle(profile=prof, factory_ids=fids, state_versions=svs)


def _atomic_write_bytes(target: Path, data: bytes) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{target.name}.tmp.", dir=str(target.parent))
    tmp_path = Path(tmp_name)
    try:
        with os.fdopen(fd, "wb") as fp:
            fp.write(data)
            fp.flush()
            os.fsync(fp.fileno())
        os.replace(tmp_path, target)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def embed_profile(profile_dir: Path, out_path: Path) -> None:
    pdir = Path(profile_dir)
    if not pdir.is_dir():
        raise BuildFeedError(f"--embed-profile requires a directory: {pdir}")
    for req in ("profile.json", "factory-ids.txt", "state-versions.json"):
        if not (pdir / req).is_file():
            raise BuildFeedError(f"Missing required profile file in {pdir}: {req}")

    bundle = load_profile_bundle(pdir)
    src = Path(__file__).read_text(encoding="utf-8")
    begin_marker = "# BEGIN_EMBEDDED_PROFILE"
    end_marker = "# END_EMBEDDED_PROFILE"
    start_idx = src.find(begin_marker)
    end_idx = src.find(end_marker)
    if start_idx == -1 or end_idx == -1 or end_idx < start_idx:
        raise BuildFeedError("Embedded profile markers not found in source script")

    payload = "\n".join(
        [
            begin_marker,
            f"EMBEDDED_PROFILE = {repr(bundle.profile)}",
            f"EMBEDDED_FACTORY_IDS = {repr(sorted(bundle.factory_ids))}",
            f"EMBEDDED_STATE_VERSIONS = {repr(bundle.state_versions)}",
            end_marker,
        ]
    )
    rendered = src[:start_idx] + payload + src[end_idx + len(end_marker) :]
    _atomic_write_bytes(Path(out_path), rendered.encode("utf-8"))
    try:
        os.chmod(out_path, 0o755)
    except OSError:
        pass


def _cpp_escape_string(value: str) -> str:
    out = ['"']
    for ch in value:
        if ch == "\\":
            out.append("\\\\")
        elif ch == '"':
            out.append('\\"')
        elif ch == "\n":
            out.append("\\n")
        elif ch == "\r":
            out.append("\\r")
        elif ch == "\t":
            out.append("\\t")
        else:
            out.append(ch)
    out.append('"')
    return "".join(out)


def emit_cpp_header(profile_path: Path, out_path: Path) -> None:
    bundle = load_profile_bundle(profile_path)
    p = bundle.profile
    licenses = p["pack_licenses"]

    lines = [
        "// Auto-generated by build_feed.py --emit-cpp-header. Do not edit by hand.",
        "#pragma once",
        "",
        "#include <array>",
        "#include <cstddef>",
        "#include <string_view>",
        "",
        "namespace generated_feed_profile",
        "{",
        "",
        f"inline constexpr std::string_view kProtocolName = {_cpp_escape_string(p['protocol_name'])};",
        f"inline constexpr std::string_view kEntryFileName = {_cpp_escape_string(p['entry_file_name'])};",
        f"inline constexpr std::string_view kPresetExtension = {_cpp_escape_string(p['preset_extension'])};",
        f"inline constexpr std::string_view kPluginId = {_cpp_escape_string(p['plugin_id'])};",
        f"inline constexpr std::string_view kPackFormat = {_cpp_escape_string(p['pack_format'])};",
        f"inline constexpr std::string_view kProductName = {_cpp_escape_string(p['product_name'])};",
        f"inline constexpr std::string_view kOfficialRepoIdText = {_cpp_escape_string(p['official_repo_id'])};",
        "",
        "struct PackLicenseEntry",
        "{",
        "  std::string_view id;",
        "  std::string_view label;",
        "  std::string_view defaultText;",
        "};",
        "",
        f"inline constexpr std::array<PackLicenseEntry, {len(licenses)}> kPackLicenses = {{{{",
    ]
    for lic in licenses:
        lines.append(
            "  {"
            f"{_cpp_escape_string(lic['id'])}, "
            f"{_cpp_escape_string(lic['label'])}, "
            f"{_cpp_escape_string(lic['default_text'])}"
            "},"
        )
    lines.extend(
        [
            "}};",
            "",
            "} // namespace generated_feed_profile",
            "",
        ]
    )
    _atomic_write_bytes(Path(out_path), "\n".join(lines).encode("utf-8"))


# ---------------------------------------------------------------------------
# Pack manifest & preset envelope scanning
# ---------------------------------------------------------------------------


def _refuse_symlink(path: Path, label: str = "path") -> None:
    if path.is_symlink():
        raise BuildFeedError(f"Refusing symlink for {label}: {path}")


def _read_regular_file(path: Path, max_bytes: int, label: str) -> bytes:
    _refuse_symlink(path, label)
    if not path.exists():
        raise BuildFeedError(f"Missing {label}: {path}")
    st = os.lstat(path)
    if not stat.S_ISREG(st.st_mode):
        raise BuildFeedError(f"{label} is not a regular file: {path}")
    if st.st_size > max_bytes:
        raise BuildFeedError(
            f"{label} exceeds size cap ({st.st_size} > {max_bytes} bytes): {path}",
            "TooLarge",
        )
    data = path.read_bytes()
    if len(data) > max_bytes:
        raise BuildFeedError(
            f"{label} exceeds size cap ({len(data)} > {max_bytes} bytes): {path}",
            "TooLarge",
        )
    return data


def parse_pack_manifest_bytes(raw_bytes: bytes, profile: dict[str, Any]) -> dict[str, Any]:
    err, doc, detail = parse_bounded_json(raw_bytes, MAX_PACK_JSON_BYTES, MAX_PROTOCOL_JSON_DEPTH)
    if err is not None:
        raise BuildFeedError(f"Invalid pack.json ({err}): {detail}", err)
    if not isinstance(doc, dict):
        raise BuildFeedError("pack.json root must be an object", "BadType")

    if doc.get("format") != profile["pack_format"]:
        raise BuildFeedError(
            f"pack.json format must equal '{profile['pack_format']}'", "WrongProtocol"
        )
    err, fmt_ver, detail = _extract_uint_in_range(doc, "format_version", 1, 1)
    if err is not None:
        raise BuildFeedError(f"pack.json format_version invalid: {detail}", err)

    pack_id = doc.get("id")
    if not isinstance(pack_id, str) or not is_canonical_lower_uuid(pack_id):
        raise BuildFeedError("pack.json id must be a canonical lowercase UUID", "BadValue")

    err, version, detail = _extract_uint_in_range(doc, "version", 1, MAX_INT32)
    if err is not None:
        raise BuildFeedError(f"pack.json version invalid: {detail}", err)

    err, _, detail = _extract_required_string(doc, "name", MAX_SHORT_TEXT_CP)
    if err is not None:
        raise BuildFeedError(f"pack.json name invalid: {detail}", err)

    pub = doc.get("publisher")
    if not isinstance(pub, dict):
        raise BuildFeedError("pack.json publisher must be an object", "BadType")
    err, _, detail = _extract_required_string(pub, "name", MAX_SHORT_TEXT_CP)
    if err is not None:
        raise BuildFeedError(f"pack.json publisher.name invalid: {detail}", err)
    err, _, detail = _extract_optional_string(pub, "website", MAX_URL_CP)
    if err is not None:
        raise BuildFeedError(f"pack.json publisher.website invalid: {detail}", err)

    lic = doc.get("license")
    if not isinstance(lic, dict):
        raise BuildFeedError("pack.json license must be an object", "BadType")
    err, _, detail = _extract_required_string(lic, "id", MAX_SHORT_TEXT_CP)
    if err is not None:
        raise BuildFeedError(f"pack.json license.id invalid: {detail}", err)
    if "text" not in lic or not isinstance(lic["text"], str):
        raise BuildFeedError("pack.json license.text must be a string", "BadType")
    norm_lic_text = normalize_multiline_text(lic["text"])
    err, detail = check_feed_string(
        norm_lic_text,
        MAX_LICENSE_TEXT_BYTES,
        allow_newline=True,
        allow_empty=True,
        max_is_bytes=True,
        field_name="license.text",
    )
    if err is not None:
        raise BuildFeedError(f"pack.json license.text invalid: {detail}", err)

    if "description" in doc:
        if not isinstance(doc["description"], str):
            raise BuildFeedError("pack.json description must be a string", "BadType")
        norm_desc = normalize_multiline_text(doc["description"])
        err, detail = check_feed_string(
            norm_desc,
            MAX_NOTES_CP,
            allow_newline=True,
            allow_empty=True,
            field_name="description",
        )
        if err is not None:
            raise BuildFeedError(f"pack.json description invalid: {detail}", err)

    banks = doc.get("banks", [])
    if not isinstance(banks, list):
        raise BuildFeedError("pack.json banks must be an array", "BadType")
    if len(banks) > MAX_BANKS:
        raise BuildFeedError("pack.json exceeds maximum bank count (200)", "LimitExceeded")
    seen_banks: set[str] = set()
    for b in banks:
        if not isinstance(b, dict):
            raise BuildFeedError("pack.json bank entry must be an object", "BadType")
        err, bid, detail = _extract_required_string(b, "id", MAX_SHORT_TEXT_CP)
        if err is not None:
            raise BuildFeedError(f"pack.json bank.id invalid: {detail}", err)
        assert bid is not None
        if not is_safe_path_segment(bid):
            raise BuildFeedError(f"pack.json bank.id is not a safe folder name: {bid}", "BadValue")
        if bid in seen_banks:
            raise BuildFeedError(f"Duplicate bank id in pack.json: {bid}", "BadValue")
        seen_banks.add(bid)
        err, _, detail = _extract_required_string(b, "name", MAX_SHORT_TEXT_CP)
        if err is not None:
            raise BuildFeedError(f"pack.json bank.name invalid: {detail}", err)
        if "description" in b:
            if not isinstance(b["description"], str):
                raise BuildFeedError("pack.json bank.description must be a string", "BadType")
            bdesc = normalize_multiline_text(b["description"])
            err, detail = check_feed_string(
                bdesc,
                MAX_NOTES_CP,
                allow_newline=True,
                allow_empty=True,
                field_name="bank.description",
            )
            if err is not None:
                raise BuildFeedError(f"pack.json bank.description invalid: {detail}", err)

    return doc


@dataclass
class _ScannedPreset:
    patch_id: str
    bank_id: str
    rel_posix: str
    raw_bytes: bytes
    sha256: str
    name: str
    category: str
    tags: list[str]
    authors: list[dict[str, str]]
    state_version: int
    min_app: str
    created_with: str
    notes: str
    notes_rel_posix: Optional[str]
    notes_raw_bytes: Optional[bytes]


def _scan_pack_presets(
    pack_dir: Path,
    pack_doc: dict[str, Any],
    bundle: ProfileBundle,
    *,
    max_preset_bytes: int,
    require_state_versions: bool,
) -> tuple[list[dict[str, Any]], list[_ScannedPreset], list[tuple[str, bytes]], list[str]]:
    """Scan presets/<bank>/*<ext> and .notes.txt files deterministically."""
    profile = bundle.profile
    ext = profile["preset_extension"]
    warnings: list[str] = []

    # Build initial banks list from pack.json (normalized multiline descriptions).
    banks_out: list[dict[str, Any]] = []
    bank_ids_seen: set[str] = set()
    for b in pack_doc.get("banks", []):
        entry: dict[str, Any] = {"id": b["id"], "name": b["name"]}
        if "description" in b and b["description"] != "":
            entry["description"] = normalize_multiline_text(b["description"])
        banks_out.append(entry)
        bank_ids_seen.add(b["id"])

    presets_dir = pack_dir / "presets"
    if not presets_dir.exists():
        return (banks_out, [], [], warnings)
    _refuse_symlink(presets_dir, "presets directory")
    if not presets_dir.is_dir():
        raise BuildFeedError(f"presets path is not a directory: {presets_dir}")

    scanned: list[_ScannedPreset] = []
    seen_patch_ids: dict[str, str] = {}
    all_pack_files: list[tuple[str, bytes]] = []
    seen_casefold: set[str] = set()

    def _register_path(rel_posix: str) -> None:
        cf = rel_posix.lower()
        if cf in seen_casefold:
            raise BuildFeedError(f"Case-folded path collision in pack: {rel_posix}", "BadPath")
        seen_casefold.add(cf)

    bank_entries = sorted(presets_dir.iterdir(), key=lambda p: p.name)
    for bank_dir in bank_entries:
        if bank_dir.name.lower() in IGNORED_OS_FILES or bank_dir.name.startswith("._"):
            continue
        _refuse_symlink(bank_dir, f"presets/{bank_dir.name}")
        if not bank_dir.is_dir():
            raise BuildFeedError(
                f"Unexpected file directly under presets/ (presets must live in presets/<bank>/): {bank_dir.name}"
            )
        bank_id = bank_dir.name
        if not is_safe_path_segment(bank_id):
            raise BuildFeedError(f"Unsafe bank folder name: {bank_id}", "BadPath")
        if bank_id not in bank_ids_seen:
            if len(banks_out) >= MAX_BANKS:
                raise BuildFeedError("Too many banks (exceeds 200)", "LimitExceeded")
            banks_out.append({"id": bank_id, "name": bank_id})
            bank_ids_seen.add(bank_id)

        children = sorted(bank_dir.iterdir(), key=lambda p: p.name)
        child_names = {c.name for c in children}
        preset_files: list[Path] = []
        notes_files: set[str] = set()

        for child in children:
            if child.name.lower() in IGNORED_OS_FILES or child.name.startswith("._"):
                continue
            _refuse_symlink(child, f"presets/{bank_id}/{child.name}")
            if child.is_dir():
                raise BuildFeedError(
                    f"Nested subdirectory inside presets/{bank_id}/ is not supported: {child.name}"
                )
            if not is_safe_path_segment(child.name):
                raise BuildFeedError(f"Unsafe preset filename: {child.name}", "BadPath")
            if child.name.endswith(ext):
                preset_files.append(child)
            elif child.name.endswith(".notes.txt"):
                notes_files.add(child.name)

        consumed_notes: set[str] = set()
        for pfile in preset_files:
            rel_posix = f"presets/{bank_id}/{pfile.name}"
            _register_path(rel_posix)
            raw = _read_regular_file(pfile, max_preset_bytes, rel_posix)
            all_pack_files.append((rel_posix, raw))

            # Locate optional .notes.txt (<file>.notes.txt or <stem>.notes.txt).
            n_full = pfile.name + ".notes.txt"
            n_stem = pfile.name[: -len(ext)] + ".notes.txt"
            has_full = n_full in child_names
            has_stem = n_stem != n_full and n_stem in child_names
            if has_full and has_stem:
                raise BuildFeedError(
                    f"Ambiguous notes files for {rel_posix}: both {n_full} and {n_stem} exist"
                )
            notes_str = ""
            notes_rel: Optional[str] = None
            notes_raw: Optional[bytes] = None
            chosen_notes_name = n_full if has_full else (n_stem if has_stem else None)
            if chosen_notes_name is not None:
                consumed_notes.add(chosen_notes_name)
                notes_rel = f"presets/{bank_id}/{chosen_notes_name}"
                _register_path(notes_rel)
                notes_raw = _read_regular_file(
                    bank_dir / chosen_notes_name, MAX_NOTES_FILE_BYTES, notes_rel
                )
                all_pack_files.append((notes_rel, notes_raw))
                try:
                    notes_decoded = notes_raw.decode("utf-8", errors="strict")
                except UnicodeDecodeError as exc:
                    raise BuildFeedError(f"Invalid UTF-8 in {notes_rel}: {exc}", "BadValue")
                notes_str = normalize_multiline_text(notes_decoded)
                err, detail = check_feed_string(
                    notes_str,
                    MAX_NOTES_CP,
                    allow_newline=True,
                    allow_empty=True,
                    field_name=notes_rel,
                )
                if err is not None:
                    raise BuildFeedError(f"Invalid notes file {notes_rel}: {detail}", err)

            # Parse & validate preset envelope.
            err, env, detail = parse_bounded_json(raw, max_preset_bytes, MAX_ENVELOPE_JSON_DEPTH)
            if err is not None:
                raise BuildFeedError(f"Invalid preset JSON in {rel_posix} ({err}): {detail}", err)
            if not isinstance(env, dict):
                raise BuildFeedError(f"Preset root must be object in {rel_posix}", "BadType")
            if env.get("format") != "adpreset":
                raise BuildFeedError(f"Preset {rel_posix} format must be 'adpreset'", "BadValue")
            if env.get("plugin") != profile["plugin_id"]:
                raise BuildFeedError(
                    f"Preset {rel_posix} plugin must be '{profile['plugin_id']}'", "BadValue"
                )
            if env.get("scope") != "full":
                raise BuildFeedError(f"Preset {rel_posix} scope must be 'full'", "BadValue")

            pid = env.get("id")
            if not isinstance(pid, str) or not is_canonical_lower_uuid(pid):
                raise BuildFeedError(
                    f"Preset {rel_posix} id must be a canonical lowercase UUID", "BadValue"
                )
            if pid in seen_patch_ids:
                raise BuildFeedError(
                    f"Duplicate preset id {pid} in {seen_patch_ids[pid]} and {rel_posix}",
                    "BadValue",
                )
            seen_patch_ids[pid] = rel_posix

            if pid in bundle.factory_ids:
                warnings.append(
                    f"Warning: preset {pid} ({rel_posix}) reuses a factory preset ID"
                )

            err, sv, detail = _extract_uint_in_range(env, "pluginStateVersion", 1, MAX_INT32)
            if err is not None:
                raise BuildFeedError(
                    f"Preset {rel_posix} pluginStateVersion invalid: {detail}", err
                )
            assert sv is not None

            min_app = ""
            if require_state_versions:
                if not bundle.state_versions:
                    raise BuildFeedError(
                        "No state-versions.json table loaded; cannot resolve min_app"
                    )
                if str(sv) not in bundle.state_versions:
                    raise BuildFeedError(
                        f"Preset {rel_posix} uses unknown pluginStateVersion {sv}", "BadValue"
                    )
                min_app = bundle.state_versions[str(sv)]

            meta = env.get("meta")
            if not isinstance(meta, dict):
                raise BuildFeedError(f"Preset {rel_posix} missing meta object", "BadType")
            err, pname, detail = _extract_required_string(meta, "name", MAX_SHORT_TEXT_CP)
            if err is not None:
                raise BuildFeedError(f"Preset {rel_posix} meta.name invalid: {detail}", err)
            assert pname is not None

            cat_val = meta.get("category", "")
            if not isinstance(cat_val, str):
                raise BuildFeedError(f"Preset {rel_posix} meta.category must be string", "BadType")
            err, detail = check_feed_string(
                cat_val, MAX_SHORT_TEXT_CP, allow_newline=False, allow_empty=True, field_name="meta.category"
            )
            if err is not None:
                raise BuildFeedError(f"Preset {rel_posix} meta.category invalid: {detail}", err)

            tags_raw = meta.get("tags", [])
            err, tags, detail = _parse_tags_array(tags_raw)
            if err is not None:
                raise BuildFeedError(f"Preset {rel_posix} meta.tags invalid: {detail}", err)

            author_raw = meta.get("author", "")
            if not isinstance(author_raw, str):
                raise BuildFeedError(f"Preset {rel_posix} meta.author must be string", "BadType")
            if author_raw == "":
                authors = [{"name": pack_doc["publisher"]["name"]}]
            else:
                err, detail = check_feed_string(
                    author_raw,
                    MAX_SHORT_TEXT_CP,
                    allow_newline=False,
                    allow_empty=False,
                    field_name="meta.author",
                )
                if err is not None:
                    raise BuildFeedError(f"Preset {rel_posix} meta.author invalid: {detail}", err)
                authors = [{"name": author_raw}]

            sha = hashlib.sha256(raw).hexdigest()
            scanned.append(
                _ScannedPreset(
                    patch_id=pid,
                    bank_id=bank_id,
                    rel_posix=rel_posix,
                    raw_bytes=raw,
                    sha256=sha,
                    name=pname,
                    category=cat_val,
                    tags=tags,
                    authors=authors,
                    state_version=sv,
                    min_app=min_app,
                    created_with=min_app,
                    notes=notes_str,
                    notes_rel_posix=notes_rel,
                    notes_raw_bytes=notes_raw,
                )
            )

        # Also validate any standalone .notes.txt files so orphan notes can't hide invalid data.
        for orphan in sorted(notes_files - consumed_notes):
            rel_posix = f"presets/{bank_id}/{orphan}"
            _register_path(rel_posix)
            raw_n = _read_regular_file(bank_dir / orphan, MAX_NOTES_FILE_BYTES, rel_posix)
            all_pack_files.append((rel_posix, raw_n))
            try:
                txt = raw_n.decode("utf-8", errors="strict")
            except UnicodeDecodeError as exc:
                raise BuildFeedError(f"Invalid UTF-8 in {rel_posix}: {exc}", "BadValue")
            err, detail = check_feed_string(
                normalize_multiline_text(txt),
                MAX_NOTES_CP,
                allow_newline=True,
                allow_empty=True,
                field_name=rel_posix,
            )
            if err is not None:
                raise BuildFeedError(f"Invalid notes file {rel_posix}: {detail}", err)

    if len(scanned) > MAX_PATCHES:
        raise BuildFeedError(
            f"Too many presets ({len(scanned)} > {MAX_PATCHES})", "LimitExceeded"
        )

    scanned.sort(key=lambda item: item.patch_id)
    all_pack_files.sort(key=lambda pair: pair[0])
    return (banks_out, scanned, all_pack_files, warnings)


# ---------------------------------------------------------------------------
# Producer core: build, interrupted recovery, pack-state, R16, R24
# ---------------------------------------------------------------------------


def _compute_pack_inputs_sha256(
    normalized_pack_doc: dict[str, Any],
    license_file_bytes: Optional[bytes],
    sorted_pack_files: list[tuple[str, bytes]],
) -> str:
    pack_no_ver = {k: v for k, v in normalized_pack_doc.items() if k != "version"}
    canon_pack = json.dumps(
        pack_no_ver, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")

    h = hashlib.sha256()
    h.update(b"pack-inputs-v1\x00")
    h.update(f"pack.json:{len(canon_pack)}\x00".encode("ascii"))
    h.update(canon_pack)
    if license_file_bytes is None:
        h.update(b"LICENSE:absent\x00")
    else:
        h.update(f"LICENSE:{len(license_file_bytes)}\x00".encode("ascii"))
        h.update(license_file_bytes)
    for rel_posix, raw in sorted(sorted_pack_files, key=lambda pair: pair[0]):
        rel_b = rel_posix.encode("utf-8")
        h.update(f"file:{len(rel_b)}:".encode("ascii"))
        h.update(rel_b)
        h.update(f":{len(raw)}\x00".encode("ascii"))
        h.update(raw)
    return h.hexdigest()


def _catalog_semantic_body(cat: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in cat.items() if k not in ("published_at", "catalog_sequence")}


def _effective_rev_notes(patch: dict[str, Any], rev: dict[str, Any]) -> str:
    if "revision_notes" in rev:
        return rev["revision_notes"]
    return patch.get("notes", "")


def _effective_rev_meta(patch: dict[str, Any], rev: dict[str, Any]) -> tuple[str, str, list[str]]:
    return (
        rev.get("name", patch["name"]),
        rev.get("category", patch["category"]),
        list(rev.get("tags", patch["tags"])),
    )


def _assemble_catalog(
    *,
    profile: dict[str, Any],
    repo_id: str,
    target_seq: int,
    published_at: str,
    pack_doc: dict[str, Any],
    banks: list[dict[str, Any]],
    scanned: list[_ScannedPreset],
    base_catalog: Optional[dict[str, Any]],
    hwm_map: dict[str, int],
) -> dict[str, Any]:
    pub_obj: dict[str, str] = {"name": pack_doc["publisher"]["name"]}
    if pack_doc["publisher"].get("website"):
        pub_obj["website"] = pack_doc["publisher"]["website"]

    lic_obj = {
        "id": pack_doc["license"]["id"],
        "text": normalize_multiline_text(pack_doc["license"]["text"]),
    }

    prev_patches_by_id: dict[str, dict[str, Any]] = {}
    if base_catalog is not None:
        for pp in base_catalog.get("patches", []):
            prev_patches_by_id[pp["id"]] = pp

    patches_out: list[dict[str, Any]] = []
    for item in scanned:
        prev_patch = prev_patches_by_id.get(item.patch_id)
        hwm = hwm_map.get(item.patch_id, 0)

        new_rev_needed = True
        retained_revs_info: list[tuple[dict[str, Any], str, str, list[str], str]] = []

        if prev_patch is not None:
            prev_revs = sorted(prev_patch["revisions"], key=lambda r: r["revision"])
            latest_prev = prev_revs[-1]
            hwm = max(hwm, latest_prev["revision"])
            prev_latest_notes = _effective_rev_notes(prev_patch, latest_prev)

            bytes_same = (
                latest_prev["object"]["sha256"] == item.sha256
                and latest_prev["object"]["bytes"] == len(item.raw_bytes)
            )
            notes_same = prev_latest_notes == item.notes
            lic_same = (
                latest_prev["license"]["id"] == lic_obj["id"]
                and latest_prev["license"]["text"] == lic_obj["text"]
            )

            for r in prev_revs:
                r_copy = json.loads(json.dumps(r))
                r_name, r_cat, r_tags = _effective_rev_meta(prev_patch, r)
                r_notes = _effective_rev_notes(prev_patch, r)
                retained_revs_info.append((r_copy, r_name, r_cat, r_tags, r_notes))

            if bytes_same and notes_same and lic_same:
                new_rev_needed = False

        if new_rev_needed:
            next_rev_num = hwm + 1
            if next_rev_num > MAX_INT32:
                raise BuildFeedError(
                    f"Patch {item.patch_id} revision exceeds INT32_MAX", "BadValue"
                )
            new_rev: dict[str, Any] = {
                "revision": next_rev_num,
                "authors": item.authors,
                "created_with": item.created_with,
                "requires": {
                    "min_app": item.min_app,
                    "state_version": item.state_version,
                },
                "object": {
                    "sha256": item.sha256,
                    "bytes": len(item.raw_bytes),
                },
                "license": dict(lic_obj),
            }
            retained_revs_info.append(
                (new_rev, item.name, item.category, list(item.tags), item.notes)
            )

        # Retain at most MAX_REVISIONS_PER_PATCH newest revisions (sorted ascending).
        retained_revs_info.sort(key=lambda tup: tup[0]["revision"])
        if len(retained_revs_info) > MAX_REVISIONS_PER_PATCH:
            retained_revs_info = retained_revs_info[-MAX_REVISIONS_PER_PATCH:]

        # Normalize per-revision revision_notes and metadata overrides relative to latest patch fields.
        latest_name, latest_cat, latest_tags, latest_notes = (
            item.name,
            item.category,
            list(item.tags),
            item.notes,
        )
        final_revs: list[dict[str, Any]] = []
        for r_dict, r_name, r_cat, r_tags, r_notes in retained_revs_info:
            r_dict.pop("revision_notes", None)
            r_dict.pop("name", None)
            r_dict.pop("category", None)
            r_dict.pop("tags", None)
            if r_notes != latest_notes:
                r_dict["revision_notes"] = r_notes
            if (r_name, r_cat, r_tags) != (latest_name, latest_cat, latest_tags):
                r_dict["name"] = r_name
                r_dict["category"] = r_cat
                r_dict["tags"] = list(r_tags)
            final_revs.append(r_dict)

        patch_entry: dict[str, Any] = {
            "id": item.patch_id,
            "bank_ids": [item.bank_id],
            "name": latest_name,
            "category": latest_cat,
            "tags": latest_tags,
        }
        if latest_notes != "":
            patch_entry["notes"] = latest_notes
        patch_entry["withdrawn"] = False
        patch_entry["revisions"] = final_revs
        patches_out.append(patch_entry)

    return {
        "protocol": profile["protocol_name"],
        "protocol_version": 1,
        "repository_id": repo_id,
        "catalog_sequence": target_seq,
        "published_at": published_at,
        "publisher": pub_obj,
        "banks": banks,
        "patches": patches_out,
    }


def _load_on_disk_catalogs(
    catalogs_dir: Path, profile: dict[str, Any]
) -> list[tuple[int, Path, bytes, str, dict[str, Any]]]:
    if not catalogs_dir.exists():
        return []
    _refuse_symlink(catalogs_dir, "catalogs directory")
    if not catalogs_dir.is_dir():
        raise BuildFeedError(f"catalogs path is not a directory: {catalogs_dir}")

    results: list[tuple[int, Path, bytes, str, dict[str, Any]]] = []
    for child in sorted(catalogs_dir.iterdir(), key=lambda p: p.name):
        if child.name.startswith("."):
            continue
        m = CATALOG_FILE_RE.match(child.name)
        if not m:
            continue
        seq = int(m.group(1))
        raw = _read_regular_file(child, MAX_CATALOG_BYTES, f"catalogs/{child.name}")
        err, parsed, detail = parse_catalog_bytes(raw, profile)
        if err is not None or parsed is None:
            raise BuildFeedError(
                f"Corrupt on-disk catalog catalogs/{child.name} ({err}): {detail}", err
            )
        if parsed["catalog_sequence"] != seq:
            raise BuildFeedError(
                f"Catalog catalogs/{child.name} sequence {parsed['catalog_sequence']} != filename {seq}",
                "BadPath",
            )
        sha = hashlib.sha256(raw).hexdigest()
        results.append((seq, child, raw, sha, parsed))
    results.sort(key=lambda tup: tup[0])
    return results


def _compute_hwm(
    on_disk_catalogs: list[tuple[int, Path, bytes, str, dict[str, Any]]],
    *,
    max_seq_exclusive: Optional[int] = None,
    max_seq_inclusive: Optional[int] = None,
) -> dict[str, int]:
    hwm: dict[str, int] = {}
    for seq, _, _, _, cat in on_disk_catalogs:
        if max_seq_exclusive is not None and seq >= max_seq_exclusive:
            continue
        if max_seq_inclusive is not None and seq > max_seq_inclusive:
            continue
        for patch in cat.get("patches", []):
            pid = patch["id"]
            for rev in patch.get("revisions", []):
                rnum = rev["revision"]
                if rnum > hwm.get(pid, 0):
                    hwm[pid] = rnum
    return hwm


def _load_pack_state(pack_state_path: Path) -> Optional[dict[str, Any]]:
    if not pack_state_path.exists():
        return None
    raw = _read_regular_file(pack_state_path, MAX_PACK_JSON_BYTES, ".pack-state.json")
    err, doc, detail = parse_bounded_json(raw, MAX_PACK_JSON_BYTES, MAX_PROTOCOL_JSON_DEPTH)
    if err is not None or not isinstance(doc, dict):
        raise BuildFeedError(f"Invalid .pack-state.json ({err}): {detail}", err)
    err, last_ver, detail = _extract_uint_in_range(doc, "last_pack_version", 1, MAX_INT32)
    if err is not None:
        raise BuildFeedError(f"Invalid .pack-state.json last_pack_version: {detail}", err)
    if not is_lower_sha256(doc.get("pack_inputs_sha256")):
        raise BuildFeedError("Invalid .pack-state.json pack_inputs_sha256", "BadValue")
    if not is_lower_sha256(doc.get("catalog_sha256")):
        raise BuildFeedError("Invalid .pack-state.json catalog_sha256", "BadValue")
    return {
        "last_pack_version": last_ver,
        "pack_inputs_sha256": doc["pack_inputs_sha256"],
        "catalog_sha256": doc["catalog_sha256"],
    }


def build_feed(
    pack_dir: Path,
    bundle: ProfileBundle,
    *,
    preserve_existing_id: bool = False,
    require_repo_id: Optional[str] = None,
    check_only: bool = False,
    published_at: Optional[str] = None,
    on_stage: Optional[Callable[[str], None]] = None,
) -> BuildResult:
    pdir = Path(pack_dir)
    profile = bundle.profile
    entry_path = pdir / profile["entry_file_name"]
    pack_json_path = pdir / "pack.json"
    pack_state_path = pdir / ".pack-state.json"
    catalogs_dir = pdir / "catalogs"
    objects_dir = pdir / "objects" / "sha256"

    if require_repo_id is not None and not is_canonical_lower_uuid(require_repo_id):
        raise BuildFeedError(
            f"--require-repo-id must be a canonical lowercase UUID: {require_repo_id}", "BadValue"
        )

    # 1. Read & validate pack.json
    raw_pack_bytes = _read_regular_file(pack_json_path, MAX_PACK_JSON_BYTES, "pack.json")
    pack_doc = parse_pack_manifest_bytes(raw_pack_bytes, profile)

    # 2. Read existing entry & committed catalog if present
    existing_entry: Optional[dict[str, Any]] = None
    entry_seq = 0
    committed_catalog: Optional[dict[str, Any]] = None
    committed_catalog_sha256: Optional[str] = None

    if entry_path.exists():
        raw_entry = _read_regular_file(entry_path, MAX_ENTRY_BYTES, profile["entry_file_name"])
        err, parsed_entry, detail = parse_entry_bytes(raw_entry, profile)
        if err is not None or parsed_entry is None:
            raise BuildFeedError(
                f"Existing {profile['entry_file_name']} is invalid ({err}): {detail}", err
            )
        existing_entry = parsed_entry
        entry_seq = existing_entry["catalog"]["sequence"]
        cat_rel = existing_entry["catalog"]["path"]
        cat_file = pdir / cat_rel
        raw_committed_cat = _read_regular_file(cat_file, MAX_CATALOG_BYTES, cat_rel)
        if len(raw_committed_cat) != existing_entry["catalog"]["bytes"]:
            raise BuildFeedError(
                f"Existing committed catalog byte length mismatch for {cat_rel}", "BadValue"
            )
        committed_catalog_sha256 = hashlib.sha256(raw_committed_cat).hexdigest()
        if committed_catalog_sha256 != existing_entry["catalog"]["sha256"]:
            raise BuildFeedError(
                f"Existing committed catalog sha256 mismatch for {cat_rel}", "BadValue"
            )
        err, committed_catalog, detail = parse_catalog_bytes(raw_committed_cat, profile)
        if err is not None or committed_catalog is None:
            raise BuildFeedError(
                f"Existing committed catalog {cat_rel} is invalid ({err}): {detail}", err
            )
        if committed_catalog["repository_id"] != existing_entry["repository_id"]:
            raise BuildFeedError(
                "Committed catalog repository_id disagrees with entry repository_id", "BadValue"
            )
        if committed_catalog["catalog_sequence"] != entry_seq:
            raise BuildFeedError(
                "Committed catalog catalog_sequence disagrees with entry sequence", "BadValue"
            )

    # 3. Normalize repository ID FIRST
    if preserve_existing_id and existing_entry is not None:
        effective_repo_id = existing_entry["repository_id"]
    else:
        effective_repo_id = pack_doc["id"]

    if existing_entry is not None and effective_repo_id != existing_entry["repository_id"]:
        raise BuildFeedError(
            f"pack.json id ({effective_repo_id}) differs from existing feed repository_id "
            f"({existing_entry['repository_id']}); pass --preserve-existing-id to keep the feed ID",
            "BadValue",
        )

    if require_repo_id is not None and effective_repo_id != require_repo_id:
        raise BuildFeedError(
            f"Effective repository_id ({effective_repo_id}) does not match "
            f"--require-repo-id ({require_repo_id})",
            "BadValue",
        )

    normalized_pack_doc = dict(pack_doc)
    normalized_pack_doc["id"] = effective_repo_id

    # 4. Read optional LICENSE and scan presets/notes
    license_file_path = pdir / "LICENSE"
    license_file_bytes: Optional[bytes] = None
    if license_file_path.exists():
        license_file_bytes = _read_regular_file(
            license_file_path, MAX_PACK_JSON_BYTES, "LICENSE"
        )

    banks_out, scanned, sorted_pack_files, warnings = _scan_pack_presets(
        pdir,
        normalized_pack_doc,
        bundle,
        max_preset_bytes=MAX_OBJECT_BYTES,
        require_state_versions=True,
    )

    for w in warnings:
        sys.stderr.write(w + "\n")

    pack_inputs_sha256 = _compute_pack_inputs_sha256(
        normalized_pack_doc, license_file_bytes, sorted_pack_files
    )

    # 5. Load .pack-state.json and on-disk catalogs
    pack_state = _load_pack_state(pack_state_path)
    last_pack_version = pack_state["last_pack_version"] if pack_state is not None else 0

    on_disk_catalogs = _load_on_disk_catalogs(catalogs_dir, profile)
    max_existing_seq = max((seq for seq, *_ in on_disk_catalogs), default=0)

    now_iso = published_at or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # 6. Compare candidate catalog against committed catalog (ignoring published_at & catalog_sequence)
    hwm_committed = _compute_hwm(on_disk_catalogs, max_seq_inclusive=entry_seq)
    baseline_candidate = _assemble_catalog(
        profile=profile,
        repo_id=effective_repo_id,
        target_seq=max(1, entry_seq),
        published_at=now_iso,
        pack_doc=normalized_pack_doc,
        banks=banks_out,
        scanned=scanned,
        base_catalog=committed_catalog,
        hwm_map=hwm_committed,
    )

    catalog_changed = True
    if committed_catalog is not None and (
        _catalog_semantic_body(baseline_candidate) == _catalog_semantic_body(committed_catalog)
    ):
        catalog_changed = False

    pack_inputs_changed = (
        pack_state is None or pack_inputs_sha256 != pack_state["pack_inputs_sha256"]
    )

    reused_existing_catalog = False
    chosen_seq = entry_seq
    chosen_catalog_doc: dict[str, Any]
    chosen_catalog_bytes: bytes
    chosen_catalog_sha256: str

    if not catalog_changed:
        assert committed_catalog is not None and committed_catalog_sha256 is not None
        chosen_seq = entry_seq
        chosen_catalog_doc = committed_catalog
        chosen_catalog_sha256 = committed_catalog_sha256
        chosen_catalog_bytes = b""

        min_ver = last_pack_version + (1 if pack_inputs_changed else 0)
        new_pack_version = max(pack_doc["version"], min_ver)
    else:
        # Inspect uncommitted on-disk catalogs above entry_seq in ascending order.
        matched_uncommitted: Optional[tuple[int, bytes, str, dict[str, Any]]] = None
        for cand_seq, _, cand_bytes, cand_sha, cand_doc in on_disk_catalogs:
            if cand_seq <= entry_seq:
                continue
            if cand_doc["repository_id"] != effective_repo_id:
                continue
            hwm_below = _compute_hwm(on_disk_catalogs, max_seq_exclusive=cand_seq)
            rebuilt = _assemble_catalog(
                profile=profile,
                repo_id=effective_repo_id,
                target_seq=cand_seq,
                published_at=cand_doc["published_at"],
                pack_doc=normalized_pack_doc,
                banks=banks_out,
                scanned=scanned,
                base_catalog=committed_catalog,
                hwm_map=hwm_below,
            )
            if _catalog_semantic_body(rebuilt) == _catalog_semantic_body(cand_doc):
                matched_uncommitted = (cand_seq, cand_bytes, cand_sha, cand_doc)
                break

        if matched_uncommitted is not None:
            chosen_seq, chosen_catalog_bytes, chosen_catalog_sha256, chosen_catalog_doc = (
                matched_uncommitted
            )
            reused_existing_catalog = True
        else:
            chosen_seq = max(entry_seq, max_existing_seq) + 1
            if chosen_seq > MAX_SAFE_INT:
                raise BuildFeedError("catalog_sequence exceeds 2^53 - 1", "BadValue")
            hwm_all = _compute_hwm(on_disk_catalogs)
            chosen_catalog_doc = _assemble_catalog(
                profile=profile,
                repo_id=effective_repo_id,
                target_seq=chosen_seq,
                published_at=now_iso,
                pack_doc=normalized_pack_doc,
                banks=banks_out,
                scanned=scanned,
                base_catalog=committed_catalog,
                hwm_map=hwm_all,
            )
            chosen_catalog_bytes = (
                json.dumps(chosen_catalog_doc, indent=2, ensure_ascii=False) + "\n"
            ).encode("utf-8")
            err, _, detail = parse_catalog_bytes(chosen_catalog_bytes, profile)
            if err is not None:
                raise BuildFeedError(
                    f"Generated catalog failed protocol validation ({err}): {detail}", err
                )
            chosen_catalog_sha256 = hashlib.sha256(chosen_catalog_bytes).hexdigest()

        if (
            pack_state is not None
            and pack_state["catalog_sha256"] == chosen_catalog_sha256
            and pack_state["pack_inputs_sha256"] == pack_inputs_sha256
        ):
            new_pack_version = max(pack_doc["version"], last_pack_version)
        else:
            new_pack_version = max(pack_doc["version"], last_pack_version + 1)

    # Reject any pack version overflow BEFORE writing anything!
    if new_pack_version > MAX_INT32:
        raise BuildFeedError(
            f"pack.version ({new_pack_version}) exceeds INT32_MAX ({MAX_INT32})", "BadValue"
        )

    # Prepare normalized pack.json and .pack-state.json payloads in memory.
    pack_needs_write = (
        pack_doc["id"] != effective_repo_id or pack_doc["version"] != new_pack_version
    )
    normalized_pack_doc["version"] = new_pack_version
    normalized_pack_bytes = (
        json.dumps(normalized_pack_doc, indent=2, ensure_ascii=False) + "\n"
    ).encode("utf-8")
    if pack_needs_write and normalized_pack_bytes == raw_pack_bytes:
        pack_needs_write = False

    new_state_doc = {
        "catalog_sha256": chosen_catalog_sha256,
        "last_pack_version": new_pack_version,
        "pack_inputs_sha256": pack_inputs_sha256,
    }
    new_state_bytes = (json.dumps(new_state_doc, indent=2, sort_keys=True) + "\n").encode("utf-8")
    existing_state_bytes = pack_state_path.read_bytes() if pack_state_path.exists() else None
    state_needs_write = existing_state_bytes != new_state_bytes

    new_entry_bytes: Optional[bytes] = None
    if catalog_changed:
        pub_obj: dict[str, str] = {"name": normalized_pack_doc["publisher"]["name"]}
        if normalized_pack_doc["publisher"].get("website"):
            pub_obj["website"] = normalized_pack_doc["publisher"]["website"]
        new_entry_doc = {
            "protocol": profile["protocol_name"],
            "protocol_version": 1,
            "repository_id": effective_repo_id,
            "publisher": pub_obj,
            "catalog": {
                "path": f"catalogs/{chosen_seq}.json",
                "sha256": chosen_catalog_sha256,
                "bytes": len(chosen_catalog_bytes),
                "sequence": chosen_seq,
            },
            "signatures": [],
        }
        new_entry_bytes = (json.dumps(new_entry_doc, indent=2, ensure_ascii=False) + "\n").encode(
            "utf-8"
        )
        err, _, detail = parse_entry_bytes(new_entry_bytes, profile)
        if err is not None:
            raise BuildFeedError(
                f"Generated entry failed protocol validation ({err}): {detail}", err
            )

    if check_only:
        if existing_entry is None:
            raise BuildFeedError(
                f"Committed feed missing {profile['entry_file_name']}", "MissingField"
            )
        validate_local_feed(pdir, bundle)
        if catalog_changed or pack_needs_write or state_needs_write:
            raise BuildFeedError("Committed feed is stale (differs from a fresh build)")
        return BuildResult(
            sequence=chosen_seq,
            pack_version=new_pack_version,
            catalog_changed=False,
            pack_inputs_changed=False,
            reused_catalog=False,
            warnings=warnings,
        )

    # 7. R24: Verify ALL retained objects exist and match (sha256, bytes) BEFORE writing catalog/entry!
    scanned_by_sha: dict[str, bytes] = {item.sha256: item.raw_bytes for item in scanned}
    required_objects: dict[str, int] = {}
    for patch in chosen_catalog_doc.get("patches", []):
        for rev in patch.get("revisions", []):
            obj_ref = rev["object"]
            required_objects[obj_ref["sha256"]] = obj_ref["bytes"]

    # First check every required object that is NOT freshly provided by scanned presets (or already exists on disk).
    objects_to_write: list[tuple[Path, bytes]] = []
    for sha, expected_len in sorted(required_objects.items()):
        obj_path = objects_dir / sha
        if obj_path.exists():
            on_disk_bytes = _read_regular_file(obj_path, MAX_OBJECT_BYTES, f"objects/sha256/{sha}")
            actual_sha = hashlib.sha256(on_disk_bytes).hexdigest()
            if len(on_disk_bytes) != expected_len or actual_sha != sha:
                raise BuildFeedError(
                    f"R24 integrity failure: retained object objects/sha256/{sha} is corrupt "
                    f"(expected {expected_len} bytes / {sha}, found {len(on_disk_bytes)} bytes / {actual_sha})",
                    "BadValue",
                )
        elif sha in scanned_by_sha:
            raw_obj = scanned_by_sha[sha]
            if len(raw_obj) != expected_len:
                raise BuildFeedError(
                    f"Object length mismatch for {sha}", "BadValue"
                )
            objects_to_write.append((obj_path, raw_obj))
        else:
            raise BuildFeedError(
                f"R24 integrity failure: retained object objects/sha256/{sha} is missing on disk",
                "MissingField",
            )

    # Materialize new objects FIRST.
    if objects_to_write:
        for obj_path, raw_obj in objects_to_write:
            _atomic_write_bytes(obj_path, raw_obj)
        # Re-verify materialized objects before proceeding.
        for obj_path, raw_obj in objects_to_write:
            chk = _read_regular_file(obj_path, MAX_OBJECT_BYTES, obj_path.name)
            if len(chk) != len(raw_obj) or hashlib.sha256(chk).hexdigest() != obj_path.name:
                raise BuildFeedError(f"Post-write verification failed for {obj_path}", "BadValue")
        if on_stage is not None:
            on_stage("objects")

    # 8. Write new immutable catalog (if changed and not reusing an interrupted catalog).
    if catalog_changed and not reused_existing_catalog:
        _atomic_write_bytes(catalogs_dir / f"{chosen_seq}.json", chosen_catalog_bytes)
        if on_stage is not None:
            on_stage("catalog")

    # 9. Atomically write normalized pack.json (skipping if unchanged).
    if pack_needs_write:
        _atomic_write_bytes(pack_json_path, normalized_pack_bytes)
        if on_stage is not None:
            on_stage("pack_json")

    # 10. Atomically write .pack-state.json (skipping if unchanged).
    if state_needs_write:
        _atomic_write_bytes(pack_state_path, new_state_bytes)
        if on_stage is not None:
            on_stage("pack_state")

    # 11. Atomically replace <entry_file_name> LAST (only when catalog changed).
    if catalog_changed:
        assert new_entry_bytes is not None
        _atomic_write_bytes(entry_path, new_entry_bytes)
        if on_stage is not None:
            on_stage("entry")

    return BuildResult(
        sequence=chosen_seq,
        pack_version=new_pack_version,
        catalog_changed=catalog_changed,
        pack_inputs_changed=pack_inputs_changed,
        reused_catalog=reused_existing_catalog,
        warnings=warnings,
    )


# ---------------------------------------------------------------------------
# Validate (local directory, single file, or URL)
# ---------------------------------------------------------------------------


def validate_local_feed(feed_dir: Path, bundle: ProfileBundle) -> None:
    pdir = Path(feed_dir)
    profile = bundle.profile
    entry_path = pdir / profile["entry_file_name"]
    raw_entry = _read_regular_file(entry_path, MAX_ENTRY_BYTES, profile["entry_file_name"])
    err, entry_doc, detail = parse_entry_bytes(raw_entry, profile)
    if err is not None or entry_doc is None:
        raise BuildFeedError(f"Invalid entry ({err}): {detail}", err)

    cat_rel = entry_doc["catalog"]["path"]
    cat_path = pdir / cat_rel
    raw_cat = _read_regular_file(cat_path, MAX_CATALOG_BYTES, cat_rel)
    if len(raw_cat) != entry_doc["catalog"]["bytes"]:
        raise BuildFeedError(
            f"Catalog byte length mismatch: expected {entry_doc['catalog']['bytes']}, got {len(raw_cat)}",
            "BadValue",
        )
    actual_cat_sha = hashlib.sha256(raw_cat).hexdigest()
    if actual_cat_sha != entry_doc["catalog"]["sha256"]:
        raise BuildFeedError(
            f"Catalog sha256 mismatch: expected {entry_doc['catalog']['sha256']}, got {actual_cat_sha}",
            "BadValue",
        )

    err, cat_doc, detail = parse_catalog_bytes(raw_cat, profile)
    if err is not None or cat_doc is None:
        raise BuildFeedError(f"Invalid catalog ({err}): {detail}", err)

    if cat_doc["repository_id"] != entry_doc["repository_id"]:
        raise BuildFeedError("Catalog repository_id does not match entry repository_id", "BadValue")
    if cat_doc["catalog_sequence"] != entry_doc["catalog"]["sequence"]:
        raise BuildFeedError("Catalog catalog_sequence does not match entry sequence", "BadValue")

    # Verify every referenced object exists on disk and matches sha256 + bytes.
    verified: set[str] = set()
    for patch in cat_doc["patches"]:
        for rev in patch["revisions"]:
            ref = rev["object"]
            sha = ref["sha256"]
            expected_bytes = ref["bytes"]
            if sha in verified:
                continue
            obj_path = pdir / "objects" / "sha256" / sha
            raw_obj = _read_regular_file(obj_path, MAX_OBJECT_BYTES, f"objects/sha256/{sha}")
            if len(raw_obj) != expected_bytes:
                raise BuildFeedError(
                    f"Object {sha} byte length mismatch: expected {expected_bytes}, got {len(raw_obj)}",
                    "BadValue",
                )
            actual_sha = hashlib.sha256(raw_obj).hexdigest()
            if actual_sha != sha:
                raise BuildFeedError(
                    f"Object {sha} sha256 mismatch: got {actual_sha}", "BadValue"
                )
            verified.add(sha)


def _fetch_bounded_url(url: str, max_bytes: int, timeout: int = 30) -> bytes:
    parsed = urllib.parse.urlparse(url)
    if parsed.scheme not in ("https", "http"):
        raise BuildFeedError(f"Unsupported URL scheme: {parsed.scheme}", "BadPath")
    req = urllib.request.Request(url, headers={"User-Agent": "build-feed/1"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = resp.read(max_bytes + 1)
    except (urllib.error.URLError, OSError) as exc:
        raise BuildFeedError(f"Failed to fetch {url}: {exc}")
    if len(data) > max_bytes:
        raise BuildFeedError(f"Response from {url} exceeded {max_bytes} bytes", "TooLarge")
    return data


def validate_remote_feed(url: str, bundle: ProfileBundle) -> None:
    profile = bundle.profile
    entry_url = url
    if not entry_url.endswith("/" + profile["entry_file_name"]) and not entry_url.endswith(
        ".json"
    ):
        entry_url = entry_url.rstrip("/") + "/" + profile["entry_file_name"]
    raw_entry = _fetch_bounded_url(entry_url, MAX_ENTRY_BYTES)
    err, entry_doc, detail = parse_entry_bytes(raw_entry, profile)
    if err is not None or entry_doc is None:
        raise BuildFeedError(f"Invalid entry ({err}): {detail}", err)

    base_url = entry_url.rsplit("/", 1)[0] + "/"
    cat_url = urllib.parse.urljoin(base_url, entry_doc["catalog"]["path"])
    raw_cat = _fetch_bounded_url(cat_url, MAX_CATALOG_BYTES)
    if len(raw_cat) != entry_doc["catalog"]["bytes"]:
        raise BuildFeedError("Remote catalog byte length mismatch", "BadValue")
    if hashlib.sha256(raw_cat).hexdigest() != entry_doc["catalog"]["sha256"]:
        raise BuildFeedError("Remote catalog sha256 mismatch", "BadValue")
    err, cat_doc, detail = parse_catalog_bytes(raw_cat, profile)
    if err is not None or cat_doc is None:
        raise BuildFeedError(f"Invalid catalog ({err}): {detail}", err)
    if cat_doc["repository_id"] != entry_doc["repository_id"]:
        raise BuildFeedError("Remote catalog repository_id mismatch", "BadValue")
    if cat_doc["catalog_sequence"] != entry_doc["catalog"]["sequence"]:
        raise BuildFeedError("Remote catalog sequence mismatch", "BadValue")


def validate_target(target: str, bundle: ProfileBundle, doc_type: Optional[str] = None) -> None:
    if target.startswith("https://") or target.startswith("http://"):
        validate_remote_feed(target, bundle)
        return
    p = Path(target)
    if p.is_dir():
        validate_local_feed(p, bundle)
        return
    if p.is_file():
        raw = _read_regular_file(p, MAX_CATALOG_BYTES, str(p))
        kind = doc_type
        if kind is None:
            # Auto-detect entry vs catalog from top-level key if valid JSON object.
            err_j, parsed, _ = parse_bounded_json(raw, MAX_CATALOG_BYTES, MAX_PROTOCOL_JSON_DEPTH)
            if err_j is None and isinstance(parsed, dict) and "catalog_sequence" in parsed:
                kind = "catalog"
            else:
                kind = "entry"
        err, detail = validate_document_bytes(raw, kind, bundle)
        if err is not None:
            raise BuildFeedError(f"{err}: {detail}", err)
        return
    raise BuildFeedError(f"Target not found: {target}")


# ---------------------------------------------------------------------------
# Deterministic R32-safe pack-zip & check-pack
# ---------------------------------------------------------------------------


def pack_zip(
    pack_dir: Path,
    out_path: Path,
    bundle: ProfileBundle,
    *,
    max_entries: int = MAX_ZIP_ENTRIES,
    max_total_uncompressed: int = MAX_ZIP_TOTAL_BYTES,
    max_zip_bytes: int = MAX_ZIP_TOTAL_BYTES,
) -> Path:
    pdir = Path(pack_dir)
    out = Path(out_path)
    profile = bundle.profile

    pack_json_path = pdir / "pack.json"
    raw_pack = _read_regular_file(pack_json_path, MAX_PACK_JSON_BYTES, "pack.json")
    pack_doc = parse_pack_manifest_bytes(raw_pack, profile)

    members: list[tuple[str, bytes]] = [("pack.json", raw_pack)]

    license_path = pdir / "LICENSE"
    if license_path.exists():
        raw_lic = _read_regular_file(license_path, MAX_PACK_JSON_BYTES, "LICENSE")
        members.append(("LICENSE", raw_lic))

    _, _, sorted_preset_files, _ = _scan_pack_presets(
        pdir,
        pack_doc,
        bundle,
        max_preset_bytes=MAX_PACK_PRESET_BYTES,
        require_state_versions=False,
    )
    members.extend(sorted_preset_files)

    # Check unique case-folded archive paths and sort canonically.
    seen_cf: set[str] = set()
    for arcname, _ in members:
        cf = arcname.lower()
        if cf in seen_cf:
            raise BuildFeedError(f"Case-folded archive collision: {arcname}", "BadPath")
        seen_cf.add(cf)

    members.sort(key=lambda pair: pair[0])

    if len(members) > max_entries:
        raise BuildFeedError(
            f"Pack archive exceeds entry limit ({len(members)} > {max_entries})",
            "LimitExceeded",
        )

    total_uncompressed = sum(len(data) for _, data in members)
    if total_uncompressed > max_total_uncompressed:
        raise BuildFeedError(
            f"Pack archive exceeds uncompressed size cap ({total_uncompressed} > {max_total_uncompressed})",
            "TooLarge",
        )

    out.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{out.name}.tmp.", dir=str(out.parent))
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        with zipfile.ZipFile(tmp_path, mode="w") as zf:
            for arcname, data in members:
                co = zlib.compressobj(level=6, method=zlib.DEFLATED, wbits=-zlib.MAX_WBITS)
                deflated = co.compress(data) + co.flush()
                if len(data) > MAX_ZIP_RATIO * max(1, len(deflated)):
                    compress_type = zipfile.ZIP_STORED
                else:
                    compress_type = zipfile.ZIP_DEFLATED

                zi = zipfile.ZipInfo(filename=arcname, date_time=FIXED_ZIP_DOS_TIME)
                zi.create_system = ZIP_UNIX_SYSTEM
                zi.external_attr = ZIP_UNIX_REG_ATTR
                if compress_type == zipfile.ZIP_DEFLATED:
                    zf.writestr(zi, data, compress_type=compress_type, compresslevel=6)
                else:
                    zf.writestr(zi, data, compress_type=compress_type)

        final_size = tmp_path.stat().st_size
        if final_size > max_zip_bytes:
            raise BuildFeedError(
                f"Final compressed zip exceeds size cap ({final_size} > {max_zip_bytes} bytes)",
                "TooLarge",
            )
        with open(tmp_path, "rb") as fp:
            os.fsync(fp.fileno())
        os.replace(tmp_path, out)
        return out
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise


def _copy_pack_tree_no_symlinks(src_dir: Path, dst_dir: Path, profile: dict[str, Any]) -> None:
    """Copy pack inputs + existing feed history into temp dir, refusing symlinks."""
    dst_dir.mkdir(parents=True, exist_ok=True)
    candidates = [
        "pack.json",
        "LICENSE",
        ".pack-state.json",
        profile["entry_file_name"],
        "presets",
        "catalogs",
        "objects",
    ]
    for name in candidates:
        s = src_dir / name
        if not s.exists() and not s.is_symlink():
            continue
        _refuse_symlink(s, name)
        d = dst_dir / name
        if s.is_file():
            shutil.copy2(s, d)
        elif s.is_dir():
            for root, dirs, files in os.walk(s, followlinks=False):
                root_p = Path(root)
                rel = root_p.relative_to(s)
                target_root = d / rel
                target_root.mkdir(parents=True, exist_ok=True)
                for dn in dirs:
                    dp = root_p / dn
                    _refuse_symlink(dp, str(dp.relative_to(src_dir)))
                for fn in files:
                    fp = root_p / fn
                    _refuse_symlink(fp, str(fp.relative_to(src_dir)))
                    shutil.copy2(fp, target_root / fn)


def check_pack(
    pack_dir: Path,
    bundle: ProfileBundle,
    *,
    preserve_existing_id: bool = False,
    require_repo_id: Optional[str] = None,
    max_entries: int = MAX_ZIP_ENTRIES,
    max_total_uncompressed: int = MAX_ZIP_TOTAL_BYTES,
    max_zip_bytes: int = MAX_ZIP_TOTAL_BYTES,
) -> BuildResult:
    pdir = Path(pack_dir)
    if not pdir.is_dir():
        raise BuildFeedError(f"Pack directory not found: {pdir}")
    with tempfile.TemporaryDirectory(prefix="build-feed-check-") as tmp:
        tmp_root = Path(tmp)
        work_dir = tmp_root / "pack"
        _copy_pack_tree_no_symlinks(pdir, work_dir, bundle.profile)
        res = build_feed(
            work_dir,
            bundle,
            preserve_existing_id=preserve_existing_id,
            require_repo_id=require_repo_id,
        )
        validate_local_feed(work_dir, bundle)
        pack_zip(
            work_dir,
            tmp_root / "check.zip",
            bundle,
            max_entries=max_entries,
            max_total_uncompressed=max_total_uncompressed,
            max_zip_bytes=max_zip_bytes,
        )
        return res


# ---------------------------------------------------------------------------
# new-id (template repo first-run initialization)
# ---------------------------------------------------------------------------


def new_id(pack_dir: Path, repo_name: str, bundle: ProfileBundle) -> dict[str, Any]:
    pdir = Path(pack_dir)
    profile = bundle.profile
    err, detail = check_feed_string(repo_name, MAX_SHORT_TEXT_CP, field_name="--name")
    if err is not None:
        raise BuildFeedError(f"Invalid --name: {detail}", err)

    pack_json_path = pdir / "pack.json"
    raw_pack = _read_regular_file(pack_json_path, MAX_PACK_JSON_BYTES, "pack.json")
    pack_doc = parse_pack_manifest_bytes(raw_pack, profile)

    # Remove copied template feed artifacts and .pack-state.json.
    for rel_file in (profile["entry_file_name"], ".pack-state.json"):
        fp = pdir / rel_file
        if fp.exists() or fp.is_symlink():
            fp.unlink()
    for rel_dir in ("catalogs", "objects"):
        dp = pdir / rel_dir
        if dp.is_symlink():
            dp.unlink()
        elif dp.is_dir():
            shutil.rmtree(dp)

    # Reset pack version to 1; replace id & name ONLY if id matches official_repo_id.
    pack_doc["version"] = 1
    if pack_doc["id"] == profile["official_repo_id"]:
        fresh_uuid = str(uuid.uuid4())
        while fresh_uuid == profile["official_repo_id"]:
            fresh_uuid = str(uuid.uuid4())
        pack_doc["id"] = fresh_uuid
        pack_doc["name"] = repo_name

    out_bytes = (json.dumps(pack_doc, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    _atomic_write_bytes(pack_json_path, out_bytes)
    return pack_doc


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="build_feed.py",
        description="Product-neutral static preset feed and pack builder (Protocol v1).",
    )
    parser.add_argument(
        "--profile",
        type=Path,
        default=None,
        help="Path to profile.json or its containing feed-profile directory.",
    )
    parser.add_argument(
        "--print-official-repo-id",
        action="store_true",
        help="Print official_repo_id from profile and exit.",
    )
    parser.add_argument(
        "--embed-profile",
        type=Path,
        default=None,
        metavar="PROFILE_DIR",
        help="Write a standalone single-file copy of this script with profile embedded.",
    )
    parser.add_argument(
        "--emit-cpp-header",
        type=Path,
        default=None,
        metavar="PROFILE_JSON",
        help="Emit a self-contained C++ header from profile.json.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=None,
        help="Output file path for --embed-profile or --emit-cpp-header.",
    )

    sub = parser.add_subparsers(dest="command")

    p_build = sub.add_parser("build", help="Build or update static feed from pack directory.")
    p_build.add_argument("pack_dir", nargs="?", type=Path, default=Path("."))
    p_build.add_argument("--profile", type=Path, default=argparse.SUPPRESS)
    p_build.add_argument("--preserve-existing-id", action="store_true")
    p_build.add_argument("--require-repo-id", type=str, default=None)
    p_build.add_argument("--check", action="store_true")

    p_check = sub.add_parser("check-pack", help="Dry-run build, validate, and pack-zip without mutating.")
    p_check.add_argument("pack_dir", nargs="?", type=Path, default=Path("."))
    p_check.add_argument("--profile", type=Path, default=argparse.SUPPRESS)
    p_check.add_argument("--preserve-existing-id", action="store_true")
    p_check.add_argument("--require-repo-id", type=str, default=None)

    p_zip = sub.add_parser("pack-zip", help="Build a deterministic R32-safe pack .zip archive.")
    p_zip.add_argument("pack_dir", nargs="?", type=Path, default=Path("."))
    p_zip.add_argument("--out", required=True, type=Path)
    p_zip.add_argument("--profile", type=Path, default=argparse.SUPPRESS)

    p_val = sub.add_parser("validate", help="Validate a local feed directory, file, or URL.")
    p_val.add_argument("target", type=str)
    p_val.add_argument("--profile", type=Path, default=argparse.SUPPRESS)
    p_val.add_argument("--doc", choices=("entry", "catalog"), default=None)

    p_new = sub.add_parser("new-id", help="Clear template feed state and assign a new pack ID if official.")
    p_new.add_argument("pack_dir", type=Path)
    p_new.add_argument("--name", required=True, type=str)
    p_new.add_argument("--profile", type=Path, default=argparse.SUPPRESS)

    return parser


def main(argv: Optional[list[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)

    try:
        if args.print_official_repo_id:
            bundle = load_profile_bundle(args.profile)
            sys.stdout.write(bundle.profile["official_repo_id"] + "\n")
            return 0

        if args.embed_profile is not None:
            if args.out is None:
                raise BuildFeedError("--embed-profile requires --out <path>")
            embed_profile(args.embed_profile, args.out)
            return 0

        if args.emit_cpp_header is not None:
            if args.out is None:
                raise BuildFeedError("--emit-cpp-header requires --out <header-path>")
            emit_cpp_header(args.emit_cpp_header, args.out)
            return 0

        if args.command is None:
            parser.print_help(sys.stderr)
            return 2

        bundle = load_profile_bundle(args.profile)

        if args.command == "build":
            build_feed(
                args.pack_dir,
                bundle,
                preserve_existing_id=args.preserve_existing_id,
                require_repo_id=args.require_repo_id,
                check_only=args.check,
            )
            return 0

        if args.command == "check-pack":
            check_pack(
                args.pack_dir,
                bundle,
                preserve_existing_id=args.preserve_existing_id,
                require_repo_id=args.require_repo_id,
            )
            return 0

        if args.command == "pack-zip":
            pack_zip(args.pack_dir, args.out, bundle)
            return 0

        if args.command == "validate":
            validate_target(args.target, bundle, doc_type=args.doc)
            return 0

        if args.command == "new-id":
            new_id(args.pack_dir, args.name, bundle)
            return 0

        parser.print_help(sys.stderr)
        return 2
    except BuildFeedError as exc:
        prefix = f"[{exc.error_code}] " if exc.error_code else ""
        sys.stderr.write(f"Error: {prefix}{exc}\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
