# T-005 Technical Design & Execution Proposal (Revision R6) — Normalized Message Data Model & Hardened WhatsApp Parser (BUG-014)

**Status:** PROPOSED — Awaiting Explicit Authorization (Design and Planning Only)  
**Baseline HEAD:** `ac0e5e8e39330deda0f94e4ba685421d44fbf480`  
**Test Baseline:** 42 passed (`python -m pytest -q`)  
**Priority Reference:** Phase 1C Backlog Reassessment (`docs/phase1c/01_BACKLOG_REASSESSMENT.md`)

### Revision Summary (R5 → R6)
- **R6 Correction 1 (Section 5.3):** Clarified `ambiguous_dates` counting: counts only **valid** slash-separated date headers with `1 <= day <= 12` and `1 <= month <= 12` (never invalid calendar dates), applied strictly when `date_format_resolved` is `"ambiguous_default_dmy"` or `"mixed_conflict_default_dmy"`, and `0` for all other statuses.
- **R6 Correction 2 (Section 4.6):** Added an explicit blank-line + malformed-header + orphaned-line recovery example confirming blank lines belong exclusively to `blank_lines`, pending blank lines are discarded on error headers without extending the prior message, and subsequent non-header lines become `orphaned_after_error`.
- **R6 Correction 3 (Section 2.3):** Clarified `message_id = f"{source_stem}:L{line_number}"` is deterministic and unique within a single parsed file, not globally unique across distinct files with identical stems (no hashing/fingerprints added).
- **R6 Correction 4 (Sections 2.3 & 5.5):** Clarified timestamp-order comparisons operate on consecutive valid records in `self.all_messages` across all message types (`TEXT`, `SYSTEM`, `MEDIA`, `DELETED`), with mixed-awareness warning emitted only for the affected consecutive pair.

---

## 1. Current Implementation Trace & Gap Analysis

### 1.1 Data Model (`chat_analyzer/models.py`)
Currently, `Message` is a minimal dataclass:
```python
@dataclass
class Message:
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0
```
**Limitations:**
- No `message_id` for deterministic provenance or downstream indexing.
- No `message_type` distinction (`text`, `media`, `system`, `deleted`).
- No source line provenance (`line_number`, `end_line_number`).
- No `media_type` / `attachment_meta` for omitted media placeholders.
- No `timezone_aware`, `tz_note`, or `parse_warnings` metadata.

### 1.2 Parser (`chat_analyzer/parsers/text_parser.py`)
`ChatParser` exposes:
- Class attributes: `WHATSAPP_PATTERN`, `WHATSAPP_ALT_PATTERN`, `WHATSAPP_ID_PATTERN`, `GENERIC_PATTERN`.
- Instance attributes: `self.messages: List[Message]`, `self.participants: set`, `self.format_detected: str = "unknown"`.
- `parse_file(filepath: Path) -> List[Message]`:
  - Scans only `lines[:50]` to detect one of 4 formats; raises `ValueError` if none match.
  - Parses timestamps with fixed `DMY` formats (`%d/%m/%Y ...`, `%d/%m/%y %H.%M`) or `datetime.fromisoformat`.
  - Silently drops system/media lines via `_is_system_message(sender, content)` without recording counts or line numbers.
  - Silently drops unmatched leading lines before the first header.
  - Sorts `self.messages` by `timestamp` at the end (`self.messages.sort(key=lambda m: m.timestamp)`).

**Known Failure Modes (BUG-014 & Phase 0/1C Audit):**
1. **Invisible Unicode Characters:** iOS/Android WhatsApp exports contain `\u200e` (LRM), `\u200f` (RLM), `\u202f` (NNBSP before AM/PM), and `\ufeff` (UTF-8 BOM), causing regex mismatches or failed `strptime` calls.
2. **12-Hour / 2-Digit Year & Separator Variants:** Variations such as `[1/2/24, 9:05:12\u202fAM]`, `1/2/24, 9:05 AM -`, `[DD/MM/YYYY, HH.MM.SS]` (dot time separator in Indonesian iOS exports), and optional seconds are inconsistently handled.
3. **Colons in Sender Names:** Patterns like `([^:]+):\s*(.*)$` break or mis-split if a sender display name contains `:`.
4. **Silent Data Loss & Uncontrolled Continuation:** Leading unmatched lines, malformed timestamps, and dropped system/media lines leave zero diagnostic trace; malformed headers can also leave continuation lines attached to an earlier unrelated message.
5. **Ambiguous Date Orders:** `01/02/2024` is parsed silently as `DMY` without any `MDY` option, `auto` detection, or ambiguity reporting.
6. **Timestamp Re-Sorting:** Sorting `self.messages` by `timestamp` destroys original source order during DST fallbacks, device clock skew, or same-minute ties.

### 1.3 Downstream Consumers (Compatibility Surface)
| Consumer | File | Exact Accesses |
| :--- | :--- | :--- |
| Privacy Wrapper | `chat_analyzer/privacy.py:28-31` | Reads `ChatParser.WHATSAPP_PATTERN`, `WHATSAPP_ALT_PATTERN`, `WHATSAPP_ID_PATTERN`, `GENERIC_PATTERN` in `_FORMAT_SPECS`. |
| Analyzer | `chat_analyzer/analysis/analyzer.py` | Iterates `List[Message]`, reading `msg.sender`, `msg.word_count`, `msg.char_count`, `msg.is_question`, `msg.timestamp`, `msg.content`. |
| Classifier | `chat_analyzer/analysis/classifier.py` | Iterates `List[Message]`, reading `msg.sender`, `msg.is_question`, `msg.timestamp`, `msg.content`. |
| Markdown Reporter | `chat_analyzer/reporting/markdown.py:53-59` | Reads `self.parser.participants`, `self.parser.messages`, `self.parser.format_detected`, `m.raw_line`, `m.timestamp`. |
| CLI | `chat_analyzer/cli/main.py:77-86`, `privacy_cli.py` | Instantiates `ChatParser()`, calls `chat_parser.parse_file(filepath)`, reads `chat_parser.participants`, `chat_parser.format_detected`, `chat_parser.messages`. |

---

## 2. Normalized Message Data Model Design

### 2.1 `MessageType` Enum
```python
class MessageType(str, Enum):
    TEXT = "text"
    MEDIA = "media"
    SYSTEM = "system"
    DELETED = "deleted"
```

### 2.2 Extended `Message` Dataclass (Constructor Compatibility Guarantee)
Keep the original 7 fields in their exact order and defaults, and append normalized fields with safe defaults:
```python
@dataclass
class Message:
    # --- Legacy fields (unchanged order & defaults) ---
    timestamp: datetime
    sender: str
    content: str
    raw_line: str
    is_question: bool = False
    word_count: int = 0
    char_count: int = 0

    # --- Normalized T-005 fields ---
    message_id: str = ""
    message_type: MessageType = MessageType.TEXT
    line_number: int = 0
    end_line_number: int = 0
    media_type: Optional[str] = None
    attachment_meta: Dict[str, Any] = field(default_factory=dict)
    timezone_aware: bool = False
    tz_note: str = "naive_local_assumed"
    parse_warnings: List[str] = field(default_factory=list)
```

### 2.3 Message Identity, Source Order & Safe Timestamp Comparison (R6)
- **Message ID Generation & Uniqueness Scope (R6):** Deterministic per parse using the source stem (when available) and 1-based start line number: `f"{source_stem}:L{line_number}"` (or `f"L{line_number}"` if parsed without a file stem). This ID is deterministic and unique **within a single parsed source file**, but is **not** guaranteed to be globally unique across different files that share the same `source_stem`. No hashing, file fingerprints, or external dependencies are introduced.
- **Stability Across Repeated Parsing:** Re-parsing the unchanged file produces identical `message_id` values every time because `line_number` is deterministic.
- **Behavior When Source Content Changes:** Inserting, deleting, or wrapping lines *above* line `k` shifts subsequent `line_number` values and therefore shifts `message_id` for records below the edit.
- **Source Line References:** Every `Message` stores 1-based inclusive `line_number` and `end_line_number`.
- **Preservation of Original Source Order:** `ChatParser` **must NOT sort `self.messages` or `self.all_messages` by `timestamp`**. Records always remain in exact file source order.
- **Safe Timestamp Order Comparison (R6):**
  - Timestamp-order checks operate on **consecutive valid records in `self.all_messages`**, regardless of whether their `message_type` is `TEXT`, `SYSTEM`, `MEDIA`, or `DELETED`.
  - Never directly compare a timezone-aware `datetime` with a naive `datetime`.
  - Compare consecutive valid records (`prev`, `curr`) **only** when `prev.timezone_aware == curr.timezone_aware`:
    - If both are naive (`False`), compare `curr.timestamp < prev.timestamp`.
    - If both are aware (`True`), compare normalized UTC instants `curr.timestamp.astimezone(timezone.utc) < prev.timestamp.astimezone(timezone.utc)` **without** mutating `curr.timestamp`.
    - If the comparison is true, append `"timestamp_out_of_order"` to `curr.parse_warnings`.
  - If `prev.timezone_aware != curr.timezone_aware`, skip that comparison and add the privacy-safe warning (`"mixed_timezone_awareness_order_skipped"`) **only for the affected consecutive pair** (in `curr.parse_warnings` and `ParseReport.warnings`).

### 2.4 Normalized Metadata Field Contracts (R5)

1. **`media_type` (`Optional[str]`):**
   - `None` for `MessageType.TEXT`, `MessageType.SYSTEM`, and `MessageType.DELETED`.
   - Normalized string values for `MessageType.MEDIA`:
     - `"image"` (`image omitted`, `gambar tidak disertakan`)
     - `"video"` (`video omitted`, `video tidak disertakan`)
     - `"audio"` (`audio omitted`, `audio tidak disertakan`)
     - `"document"` (`document omitted`, `dokumen tidak disertakan`)
     - `"sticker"` (`sticker omitted`, `stiker tidak disertakan`)
     - `"gif"` (`GIF omitted`, `GIF tidak disertakan`)
     - `"contact"` (`Contact card omitted`, `Kartu kontak tidak disertakan`)
     - `"attachment"` (generic `<attached: ...>` or `... (file attached)` when no specific media keyword matches)
     - `"unknown"` (`<Media omitted>`, `<Media tidak disertakan>`, or unclassified media placeholder)

2. **`attachment_meta` (`Dict[str, Any]`):**
   - `{}` for non-media messages.
   - For `MessageType.MEDIA`, a minimal structural dictionary containing only facts directly observed in the source line:
     - `"marker_style"`: `"omitted"` | `"attached"` | `"generic_omitted"`
     - `"has_filename"`: `bool` (`True` only if the source placeholder explicitly names an attachment token, without inventing file names, sizes, or MIME types, and without duplicating unnecessary personal content).
     - `"extension"`: optional lowercase file extension (e.g. `".pdf"`, `".jpg"`) **only** when `has_filename` is `True` and an extension is explicitly present.

3. **`timezone_aware` (`bool`) and `tz_note` (`str`):**
   - `timezone_aware`: `True` iff `timestamp.tzinfo is not None and timestamp.utcoffset() is not None`; otherwise `False`.
   - `tz_note`:
     - `"explicit_utc"` when explicit `Z`, `+00:00`, or `-00:00` offset is present.
     - `"explicit_offset"` when an explicit non-UTC `±HH:MM` offset is present.
     - `"naive_local_assumed"` when `timezone_aware is False`.
   - Never silently assign a timezone (`tzinfo`) to naive timestamps.

---

## 3. `ParseReport` Semantics & Accounting Invariants

### 3.1 Precise Definitions (R5: `line_references` Removed)
`line_references` has no distinct required consumer in T-005 (as `LineDiagnostic.line_number` and `Message.line_number`/`end_line_number` already carry line provenance) and is removed from `ParseReport`:

```python
@dataclass
class LineDiagnostic:
    line_number: int
    reason: str       # "leading_unparsed" | "invalid_timestamp" | "unclassified_header" | "orphaned_after_error"
    detail: str = ""  # Structural reason only; never contains raw message body
    line_length: int = 0

@dataclass
class ParseReport:
    source_file: str
    format_detected: str
    date_format_requested: str      # "dmy" | "mdy" | "auto"
    date_format_resolved: str       # "dmy" | "mdy" | "iso" | "ambiguous_default_dmy" | "mixed_conflict_default_dmy" | "no_valid_slash_dates" | "none"
    date_ambiguity_detected: bool = False

    # --- 1. Physical Input Line Partition (1-to-1 over all physical lines) ---
    total_lines: int = 0
    blank_lines: int = 0
    header_lines_parsed: int = 0
    continuation_lines: int = 0
    unparsed_lines: int = 0

    # --- 2. Normalized Message Record Partition (1-to-1 over self.all_messages) ---
    total_records: int = 0
    parsed_messages: int = 0        # MessageType.TEXT count (== len(self.messages) == len(parse_file()))
    system_messages: int = 0        # MessageType.SYSTEM count
    media_messages: int = 0         # MessageType.MEDIA count
    deleted_messages: int = 0       # MessageType.DELETED count

    # --- 3. Diagnostic Event Counters (non-partition metadata) ---
    ambiguous_dates: int = 0        # See counting rule in Section 5.3
    invalid_timestamps: int = 0     # Subset of unparsed_lines that matched header shape but failed timestamp parsing
    warnings: List[str] = field(default_factory=list)
    diagnostics: List[LineDiagnostic] = field(default_factory=list)
```

### 3.2 Mathematical Invariants
1. **Physical Line Conservation:**
   $$\text{total\_lines} = \text{blank\_lines} + \text{header\_lines\_parsed} + \text{continuation\_lines} + \text{unparsed\_lines}$$
2. **Record Conservation:**
   $$\text{header\_lines\_parsed} = \text{total\_records} = \text{parsed\_messages} + \text{system\_messages} + \text{media\_messages} + \text{deleted\_messages}$$
3. **Returned Slice Identity:**
   $$\text{len}(\text{parse\_file}(\text{filepath})) = \text{len}(\text{self.messages}) = \text{parsed\_messages}$$
4. **Error Subset Bound:**
   $$\text{invalid\_timestamps} \le \text{unparsed\_lines}$$

---

## 4. Hardened `ChatParser` Design (`chat_analyzer/parsers/text_parser.py`)

### 4.1 Parser State Reset
At the beginning of **every** `parse_file()` invocation, `ChatParser` **must** reset all per-file state:
- `self.messages = []`
- `self.all_messages = []`
- `self.participants = set()`
- `self.format_detected = "unknown"`
- `self.parse_report = None`

### 4.2 Format Detection Beyond `lines[:50]` & No-Format-Detected Behavior
- **Full-File Scan for First Valid Header:** Scan all non-blank normalized lines sequentially from line 1 until the **first** line matching one of the supported header formats (`whatsapp`, `whatsapp_alt`, `whatsapp_id`, `generic`).
- **Late-Starting Headers:** Valid headers appearing after line 50 are detected identically to headers on line 1; all prior non-blank lines are recorded as `leading_unparsed` diagnostics (`unparsed_lines += 1`).
- **No Format Detected:** If the entire file is scanned and **no** line matches any supported header format:
  1. `self.format_detected` remains `"unknown"`.
  2. `self.parse_report` **is populated** before raising (`format_detected="unknown"`, `date_format_resolved="none"`, `total_lines`, `blank_lines`, `unparsed_lines`, `header_lines_parsed=0`, `diagnostics` containing `leading_unparsed` entries).
  3. `parse_file()` raises `ValueError("No supported chat format detected in file.")`.
  4. **No raw message content** is embedded in the `ValueError` message or `ParseReport.diagnostics`.

### 4.3 Preserving `PrivacyWrapper` Compatibility
`PrivacyWrapper._FORMAT_SPECS` (`chat_analyzer/privacy.py:28-31`) directly accesses `ChatParser.WHATSAPP_PATTERN`, `WHATSAPP_ALT_PATTERN`, `WHATSAPP_ID_PATTERN`, and `GENERIC_PATTERN`. Those 4 class attributes **must remain defined** on `ChatParser` with compatible capture groups.

### 4.4 Unicode Normalization Before Matching
Before regex matching or timestamp parsing, normalize a working copy `clean_line` while keeping `raw_line` intact:
- Strip UTF-8 BOM `\ufeff`.
- Strip directional formatting characters `\u200e` (LRM), `\u200f` (RLM), `\u202a-\u202e`, `\u2066-\u2069`.
- Replace `\u202f` (NNBSP) and `\u00a0` (NBSP) with ASCII space `" "`.
- Strip trailing `\r\n`.

### 4.5 Explicit Header, Sender, and System-Event Rules (R5)

#### 4.5.1 User Message Extraction (`sender` + `content`)
- Split on the first `": "` (`payload.split(": ", 1)`), or if `payload` ends with `":"` (e.g., `"Alice:"`), split `sender = payload[:-1]`, `content = ""`.
- Classify `content` in strict order:
  1. **Deleted (`MessageType.DELETED`):** `"This message was deleted"`, `"You deleted this message"`, `"Pesan ini telah dihapus"`, `"Anda menghapus pesan ini"`.
  2. **Media (`MessageType.MEDIA`):** `"<Media omitted>"`, `"<Media tidak disertakan>"`, `"image omitted"`, `"video omitted"`, `"audio omitted"`, `"sticker omitted"`, `"document omitted"`, `"GIF omitted"`, `"Contact card omitted"`, `"<attached: ...>"`, `"(file attached)"`, populating `media_type` and `attachment_meta` per Section 2.4.
  3. **Text (`MessageType.TEXT`):** All other extracted user messages.

#### 4.5.2 Specific System-Event Classification (`MessageType.SYSTEM` — R5)
- **Core Rule:** Never treat capitalization alone as evidence of a contact identity (including in E2EE/security notices). Supported actor/target tokens are restricted strictly to:
  - Self pronouns: `You` / `Anda` / `you`
  - Phone numbers: `\+\d[\d\s\-]{5,20}`
  - Push-name tilde contacts: `~[^\n\.!\?]{1,40}`
- If an actor/target cannot be reliably identified with these conventions, classify the header as `unclassified_header`, **never** `SYSTEM`.

| Category | Strict WhatsApp Export Templates (Anchored `^...$`) | Positive Examples (`SYSTEM`) | Negative Examples (`unclassified_header`) |
| :--- | :--- | :--- | :--- |
| **1. E2EE & Security Notices** | `^(?:Messages and calls are end-to-end encrypted\.|Pesan dan panggilan terenkripsi secara end-to-end\.)(?: No one outside of this chat.*)?$`<br>`^(?:Your security code with (?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) changed\.|Kode keamanan Anda dengan (?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) telah berubah\.)(?: Tap to learn more\.| Ketuk untuk info selengkapnya\.)?$` | `"Messages and calls are end-to-end encrypted."`<br>`"Your security code with +62 812-3456-7890 changed. Tap to learn more."` | `"Your security code with Alice changed."`<br>`"We discussed end-to-end encrypted apps today."` |
| **2. Group Creation** | `^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:created group|membuat grup) "[^"]+"$` | `"You created group \"Project Team\""`<br>`"+62 812-3456-7890 membuat grup \"Keluarga\""` | `"Alice created group notes for us"`<br>`"I created group slides"` |
| **3. Group Membership (`added`/`removed`/`left`/`joined`)** | `^(?:You were added|Anda ditambahkan|You left|Anda keluar)$`<br>`^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:added|menambahkan|removed|mengeluarkan) (?:you|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40})$`<br>`^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:joined using this group's invite link|joined from the community|bergabung menggunakan tautan undangan grup ini|bergabung dari komunitas)$`<br>`^(?:\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:left|keluar)$` | `"You added +62 812-3456-7890"`<br>`"+62 812-3456-7890 removed ~Bob"`<br>`"~Rina joined using this group's invite link"`<br>`"+62 812-3456-7890 left"`<br>`"You were added"` | `"I added milk"`<br>`"They removed chairs"`<br>`"Someone joined the meeting"`<br>`"She left her keys"`<br>`"Alice added some notes"` |
| **4. Group Metadata & Settings** | `^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:changed the subject(?: from "[^"]+" to "[^"]+"| to "[^"]+")|mengubah subjek(?: menjadi "[^"]+")?)$`<br>`^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:changed|deleted) this group's icon$` / `^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:mengubah|menghapus) ikon grup ini$`<br>`^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:changed|deleted) the group description$` / `^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:mengubah|menghapus) deskripsi grup$`<br>`^(?:You|Anda|\+\d[\d\s\-]{5,20}|~[^\n\.!\?]{1,40}) (?:turned on|turned off|mengaktifkan|menonaktifkan) disappearing messages\.?.*$` | `"You changed the subject from \"A\" to \"B\""`<br>`"~Bob deleted this group's icon"` | `"Alice changed the subject during lunch"`<br>`"They changed the description of the task"` |
| **5. Missed Call Notices** | `^(?:Missed (?:voice|video|group voice|group video) call|Panggilan (?:suara|video) tak terjawab)(?:, (?:Tap to call back|Ketuk untuk menelepon kembali))?$` | `"Missed voice call"`<br>`"Panggilan video tak terjawab"` | `"I missed voice call practice"` |

#### 4.5.3 System Message Record Contract (R5)
Every accepted system event produces a normalized `Message` record with:
- `sender = "__system__"`
- `message_type = MessageType.SYSTEM`
- `content` = normalized system payload
- `raw_line` = original source line
- `line_number` and `end_line_number` = 1-based inclusive source line range
- `word_count = 0`, `char_count = 0`, `is_question = False` (finalized as zero/false so system notices never affect user word/question metrics)
- **Storage & Reporting:** Stored in `self.all_messages` (incrementing `header_lines_parsed`, `total_records`, and `system_messages` in `ParseReport`), and **excluded** from `self.messages`, `parse_file()` return list, and `self.participants`.

### 4.6 Explicit Parser Recovery State & Multiline/Blank-Line Accounting
Maintain `current_msg: Optional[Message] = None`, `pending_blank_lines: int = 0`, and `recovery_after_error: bool = False`:

- **Blank-Line Exclusivity Rules:**
  1. Every blank line **always** belongs exclusively to `blank_lines` (`blank_lines += 1`), never to `continuation_lines` or `unparsed_lines`, and no physical line is ever counted in more than one bucket.
  2. Blank lines do **not** independently change `recovery_after_error` or `current_msg`.
  3. Blank lines **between messages** do **not** extend the previous message's `end_line_number`.
  4. **Trailing blank lines at EOF** do **not** extend the final message's `end_line_number`.
  5. **Internal blank lines** are preserved in `content` and `raw_line` (via `pending_blank_lines`) **only** when followed by a continuation line belonging to the same message.

- **Recovery & Continuation Transitions:**
  - `leading_unparsed`: Non-blank, non-header line when `current_msg is None` and `recovery_after_error is False` (`unparsed_lines += 1`).
  - `invalid_timestamp` / `unclassified_header`: Finalize prior `current_msg`, discard `pending_blank_lines = 0`, set `current_msg = None`, set `recovery_after_error = True` (`unparsed_lines += 1`).
  - `orphaned_after_error`: Non-blank, non-header line when `current_msg is None` and `recovery_after_error is True` (`unparsed_lines += 1`).
  - Valid classified header: Finalize prior `current_msg`, discard `pending_blank_lines = 0`, set `current_msg = new_msg`, reset `recovery_after_error = False` (`header_lines_parsed += 1`).
  - Continuation line (`current_msg is not None`): Append `"\n" * (1 + pending_blank_lines) + clean_line` to `content` and `"\n" * (1 + pending_blank_lines) + raw_line` to `raw_line`, set `end_line_number = line_num`, reset `pending_blank_lines = 0`, increment `continuation_lines += 1`.
  - Metric finalization (`word_count`, `char_count`, `is_question`) runs **once upon message finalization** (next header or EOF) for `MessageType.TEXT` (`0`/`False` for `SYSTEM`/`MEDIA`/`DELETED`).

- **Concrete Line-by-Line Accounting Example:**
  ```text
  Line 1: [01/02/2024, 10:00] Alice: Hello
  Line 2:
  Line 3: world
  Line 4:
  Line 5: [01/02/2024, 10:01] Bob: Hi
  Line 6:
  ```
  - **Line 1:** Valid header -> `header_lines_parsed += 1`, `msg1.line_number = 1, end_line_number = 1`.
  - **Line 2:** Blank line -> `blank_lines += 1`, `pending_blank_lines = 1`.
  - **Line 3:** Continuation line -> `continuation_lines += 1`, `msg1.content = "Hello\n\nworld"`, `msg1.end_line_number = 3`, `pending_blank_lines = 0`.
  - **Line 4:** Blank line -> `blank_lines += 1`, `pending_blank_lines = 1`.
  - **Line 5:** Valid header -> finalizes `msg1` (`end_line_number` stays `3`), discards `pending_blank_lines = 0`, `header_lines_parsed += 1`, `msg2.line_number = 5, end_line_number = 5`.
  - **Line 6:** Trailing blank line at EOF -> `blank_lines += 1`; at EOF `msg2` finalizes with `end_line_number = 5`.
  - **Totals:** `total_lines = 6`, `blank_lines = 3` (lines 2, 4, 6), `header_lines_parsed = 2` (lines 1, 5), `continuation_lines = 1` (line 3), `unparsed_lines = 0`. Check: `3 + 2 + 1 + 0 = 6 == total_lines`.

- **Concrete Line-by-Line Accounting Example 2 (Blank Line + Error Header + Orphaned Line — R6):**
  ```text
  Line 1: [01/02/2024, 10:00] Alice: Active message
  Line 2:
  Line 3: [99/99/2024, 10:05] Bob: Broken header
  Line 4: extra body after error
  Line 5: [01/02/2024, 10:06] Alice: Recovered
  ```
  - **Line 1:** Valid header -> `header_lines_parsed += 1`, `msg1.line_number = 1, end_line_number = 1`.
  - **Line 2:** Blank line -> counted exclusively as `blank_lines += 1`, `pending_blank_lines = 1`.
  - **Line 3:** Malformed header (`invalid_timestamp`) -> finalizes `msg1` (discarding `pending_blank_lines = 0` so `msg1.content`, `msg1.raw_line`, and `msg1.end_line_number = 1` are **not** extended by Line 2), records `LineDiagnostic(3, "invalid_timestamp")`, sets `current_msg = None` and `recovery_after_error = True` (`unparsed_lines += 1`, `invalid_timestamps += 1`).
  - **Line 4:** Non-header, non-blank line while `recovery_after_error is True` -> recorded as `LineDiagnostic(4, "orphaned_after_error")` (`unparsed_lines += 1`); does **not** attach to `msg1`.
  - **Line 5:** Valid header -> resets `recovery_after_error = False`, starts `msg2` (`line_number = 5, end_line_number = 5`, `header_lines_parsed += 1`).
  - **Totals:** `total_lines = 5`, `blank_lines = 1` (line 2), `header_lines_parsed = 2` (lines 1, 5), `continuation_lines = 0`, `unparsed_lines = 2` (lines 3, 4). Check: `1 + 2 + 0 + 2 = 5 == total_lines`.

---

## 5. Date Resolution, Ambiguity & Two-Digit Year Policy (R5)

Add `date_format: str = "dmy"` to `ChatParser.__init__(self, date_format: str = "dmy")` and `parse_file(self, filepath: Path, date_format: Optional[str] = None) -> List[Message]`. Valid values: `"dmy"`, `"mdy"`, `"auto"` (any other value raises `ValueError`).

### 5.1 Separation of ISO-8601 vs Slash-Separated Dates
- **ISO-8601 Timestamps (`YYYY-MM-DD`, e.g., `generic` format):** Always parsed independently via ISO-8601 rules regardless of `date_format`.
- **ISO-Only Files:** `date_format_resolved = "iso"`, `date_ambiguity_detected = False`, `ambiguous_dates = 0`.
- **Files Mixing ISO with Valid Slash-Separated Dates:** ISO headers parse via ISO-8601; slash headers follow the requested/resolved DMY/MDY order.

### 5.2 Strict DMY / MDY & `auto` Rules
1. **`"dmy"` (Default):** Parses `a/b/yy(yy)` strictly as `day=a, month=b`. If `b > 12`, fails as `invalid_timestamp`.
2. **`"mdy"` (Explicit):** Parses `a/b/yy(yy)` strictly as `month=a, day=b`. If `a > 12`, fails as `invalid_timestamp`.
3. **`"auto"` Detection Rules (Slash-Separated Dates Only):**
   - For each slash token `(a, b, year)` (with 2-digit years expanded via Section 5.6):
     - Check `is_valid_dmy` and `is_valid_mdy`. Tokens where neither holds (`31/02/2024`, `13/13/2024`, `00/05/2024`) are invalid for inference and fail as `invalid_timestamp`.
   - **No Valid Slash Dates (`no_valid_slash_dates`):** Slash tokens exist, but zero tokens are valid under DMY or MDY -> `date_format_resolved = "no_valid_slash_dates"`, `date_ambiguity_detected = False`, `ambiguous_dates = 0` (ISO headers in mixed files still parse normally with a warning).
   - **Unambiguous DMY:** At least one valid DMY-only token and zero valid MDY-only tokens -> `date_format_resolved = "dmy"`, `date_ambiguity_detected = False`, `ambiguous_dates = 0`.
   - **Unambiguous MDY:** At least one valid MDY-only token and zero valid DMY-only tokens -> `date_format_resolved = "mdy"`, `date_ambiguity_detected = False`, `ambiguous_dates = 0`.
   - **Ambiguous Dates (`ambiguous_default_dmy`):** Valid slash tokens exist and all satisfy `a <= 12 and b <= 12` -> `date_format_resolved = "ambiguous_default_dmy"`, `date_ambiguity_detected = True`, emit warning.
   - **Mixed-Format Files (`mixed_conflict_default_dmy`):** Both valid DMY-only and valid MDY-only tokens exist -> `date_format_resolved = "mixed_conflict_default_dmy"`, `date_ambiguity_detected = True`, emit conflict warning, parse using DMY fallback.

### 5.3 Exact Counting Rule for `ambiguous_dates` (R6)
- `ambiguous_dates` counts **only valid** slash-separated date headers (validated via `_expand_two_digit_year` and calendar rules) where **both** day and month components are in `1..12` (`1 <= a <= 12 and 1 <= b <= 12`, i.e., `is_valid_dmy and is_valid_mdy`).
- Invalid calendar dates (e.g., `13/13/2024`, `31/02/2024`, `00/05/2024`) **never** count as ambiguous.
- The count is applied **only** when `date_format_resolved` is `"ambiguous_default_dmy"` or `"mixed_conflict_default_dmy"`.
- For all other resolution statuses (`"dmy"`, `"mdy"`, `"iso"`, `"no_valid_slash_dates"`, `"none"`), `ambiguous_dates = 0`.
- Inference and final timestamp parsing share the exact same calendar validation and `_expand_two_digit_year` logic so counts and parsed records are always consistent.

### 5.4 Impossible Dates
- Dates such as `13/13/2024`, `31/02/2024`, or `00/05/2024` always fail `datetime` validation, increment `invalid_timestamps` and `unparsed_lines`, emit `LineDiagnostic(reason="invalid_timestamp")`, and trigger `recovery_after_error = True`.

### 5.5 Safe Timestamp Order Comparison (See Section 2.3)
- Consecutive valid records in `self.all_messages` (across all message types: `TEXT`, `SYSTEM`, `MEDIA`, `DELETED`) compare timestamps only when `prev.timezone_aware == curr.timezone_aware` (normalized to UTC for aware records without modifying stored timestamps). Incompatible awareness skips comparison and emits `"mixed_timezone_awareness_order_skipped"` only for the affected consecutive pair.

### 5.6 Explicit Two-Digit Year Policy (R5)
- **Deterministic Pivot Boundary:** Two-digit years `yy` (`00–99`) use the POSIX/Python `strptime("%y")` century mapping:
  - `00 <= yy <= 68` -> `2000 + yy` (`2000–2068`)
  - `69 <= yy <= 99` -> `1900 + yy` (`1969–1999`)
- **Single Shared Helper:** Both `auto` date-format inference and final timestamp parsing call the **exact same** `_expand_two_digit_year(yy: int) -> int` helper, ensuring inference and parsing can never interpret the same two-digit-year date differently (e.g., leap-year validation on `29/02/00` vs `29/02/99`).

---

## 6. Privacy & Diagnostic Hygiene

- **No Automatic Raw Content Logging:** `ChatParser`, `ParseReport`, and `LineDiagnostic` **must never** automatically print, log, or embed raw message text in `warnings` or exceptions (including `ValueError` when no format is detected).
- **Minimum Information in `LineDiagnostic`:** Store only `line_number` (int), `reason` (categorical code), `detail` (structural description without echoing message body), and `line_length` (int).

---

## 7. Compatibility & Instance Sharing Contract

- **Constructor Compatibility Guarantee:** Existing positional and keyword construction of `Message` using the original 7 fields (`timestamp`, `sender`, `content`, `raw_line`, `is_question`, `word_count`, `char_count`) remains fully compatible.
- **Dataclass Surface Impact:** Adding new dataclass fields to `Message` changes `dataclasses.fields(Message)`, `dataclasses.asdict(msg)`, `repr(msg)`, equality (`msg1 == msg2`), and full-object serialization if external code inspects or compares all dataclass fields rather than accessing attributes by name.
- **`parse_file()` Return & `self.messages` vs `self.all_messages`:**
  - `self.all_messages` stores all normalized `Message` records in source order.
  - `self.messages` stores `[m for m in self.all_messages if m.message_type == MessageType.TEXT]`.
  - `parse_file()` returns `list(self.messages)` (a distinct shallow list referencing the same `Message` instances).
  - Downstream consumers treat `Message` instances as read-only after `parse_file()` returns.
- **Participants:** `self.participants` includes senders of `TEXT` (and `MEDIA`/`DELETED`) messages, strictly excluding `"__system__"`.

---

## 8. Test Strategy

Tests in `tests/test_models.py` and `tests/test_parser.py` will cover:
1. 7-field positional/keyword `Message(...)` constructor compatibility + normalized field defaults.
2. `MessageType` values, `media_type` allowed values, `attachment_meta` minimal schema, and `timezone_aware`/`tz_note` contracts.
3. Unicode normalization (`\ufeff`, `\u200e`, `\u200f`, `\u202f`).
4. Format detection beyond `lines[:50]` AND no-format-detected (`ValueError`, `format_detected == "unknown"`, `parse_report` populated, no raw content in exception).
5. iOS 12h AM/PM, Indonesian dot time separator (`HH.MM.SS`), Android dash formats, and generic ISO (`timezone_aware`, `tz_note`).
6. Colons in sender names (`Support:Tier1: Hello: world`).
7. **System-event templates & record contract (R5):** Positive tests (`You`, `Anda`, `+\d...`, `~pushname`), `SYSTEM` record contract (`sender="__system__"`, `word_count=0`, excluded from `self.messages` and `self.participants`), and negative tests verifying `"Your security code with Alice changed."`, `"I added milk"`, `"They removed chairs"`, `"Someone joined the meeting"`, `"She left her keys"`, and `"Alice added some notes"` become `unclassified_header`.
8. Multiline & blank-line accounting: 6-line fixture verifying `blank_lines` exclusivity, `end_line_number`, internal blank line preservation, and metric finalization upon completion.
9. Recovery state (`recovery_after_error`): `leading_unparsed`, `orphaned_after_error` (including across blank lines), and reset on next valid header.
10. **Safe timestamp order comparison (R5):** Ordinary out-of-order records (`"timestamp_out_of_order"`), aware UTC comparison without mutation, and mixed aware/naive consecutive records skipping comparison with `"mixed_timezone_awareness_order_skipped"`.
11. `message_id` stability across repeated parsing and documented shift on upstream line insertion.
12. **Date resolution & two-digit year boundary (R5):** `no_valid_slash_dates`, mixed ISO + invalid slash dates, `mixed_conflict_default_dmy`, `iso`, `dmy`, `mdy`, `auto`, plus two-digit-year boundary tests (`31/12/68 -> 2068`, `01/01/69 -> 1969`, `29/02/00` valid vs `29/02/99` invalid).
13. Sequential parser reuse: two different files parsed sequentially with the same `ChatParser` instance with zero cross-file state leakage.
14. `ParseReport` mathematical invariants (without `line_references`) + privacy check.
15. Instance sharing check + end-to-end regression (`ChatAnalyzer`, `MarkdownReporter`, `PrivacyWrapper`).

---

## 9. Scope, Sequence, Risks, Rollback & Exclusions

- **Allowed Files:** `chat_analyzer/models.py`, `chat_analyzer/parsers/text_parser.py`, `chat_analyzer/parsers/__init__.py`, `tests/test_models.py`, `tests/test_parser.py`.
- **Sequence:** (1) Extend `models.py` + `tests/test_models.py` -> (2) Harden `text_parser.py` + `parsers/__init__.py` -> (3) Expand `tests/test_parser.py` -> (4) Run full `python -m pytest -q`.
- **Rollback (Explicit File Paths Only):**
  `git checkout -- chat_analyzer/models.py chat_analyzer/parsers/text_parser.py chat_analyzer/parsers/__init__.py tests/test_models.py tests/test_parser.py`
- **Explicit Exclusions:** `T-006` (Turn/Episode engine), `T-007` (Emotion Timeline), `T-008` (Evidence Retrieval), `T-009` (Reporting/CLI fixes), `T-011` (AI integration), `T-013` (Telegram/Signal adapters), and GUI features.
