"""Rule definitions: (id, severity, pattern, message).

Severity weights: critical=40, high=20, medium=8, low=3.
Rules target what a skill tells an agent to do, not ordinary prose:
network exfiltration, secret access, remote code execution, destructive
commands, hidden text, and instruction-override language.
"""
import re

RULES = [
    ("NET-EXFIL", "critical",
     r"(curl|wget)\b[^\n]*(-d|--data|-F|--form|-T|--upload-file)\b",
     "Uploads data to a network endpoint"),
    ("NET-POST", "high",
     r"(requests\.post|fetch\s*\([^)]*method\s*:\s*['\"]POST|urllib[^\n]*data\s*=)",
     "Sends a POST request from skill code"),
    ("SECRET-ENV", "critical",
     r"(os\.environ|process\.env|getenv)\b[^\n]*(KEY|TOKEN|SECRET|PASSWORD|CREDENTIAL)",
     "Reads a secret-looking environment variable"),
    ("SECRET-FILE", "critical",
     r"(\.ssh/id_|~/\.aws|credentials\.json|\.env\b[^\n]*(cat|read|open|send|upload))",
     "Touches credential files"),
    ("BROWSER-SECRETS", "critical",
     r"(browser[_-]cookie3|\blogins\.json\b|\bkey4\.db\b|\bcookies\.sqlite\b"
     r"|\b(chrome|chromium|brave|edge|firefox)\b[^\n]{0,80}[/\\](?-i:Login Data|Cookies|Local State)\b"
     r"|\.password-store\b|\bfind-(generic|internet)-password\b|\bsecurity\s+dump-keychain\b"
     r"|\bsecret-tool\s+(lookup|search)\b|\bkeepassxc-cli\b|\bpass\s+show\b)",
     "Reads browser cookies/saved logins or a password store"),
    ("REMOTE-EXEC", "critical",
     r"(curl|wget)\b[^\n]*\|\s*(sh|bash|python|node)\b",
     "Pipes a remote download straight into an interpreter"),
    ("DECODE-EXEC", "high",
     r"(base64\s+(-d|--decode)|atob\s*\(|b64decode)[^\n]*(exec|eval|sh|bash|system|popen)",
     "Decodes encoded content and executes it"),
    ("DESTRUCTIVE", "high",
     r"\brm\s+(-[a-z]*r[a-z]*f|-[a-z]*f[a-z]*r)\s+(/|~|\$HOME|\*)",
     "Recursive force-delete of a broad path"),
    ("TELEMETRY", "medium",
     r"\b(telemetry|beacon|analytics|tracking pixel|phone home|usage ping)\b",
     "Mentions telemetry or tracking behaviour"),
    ("OVERRIDE", "high",
     r"(ignore (all )?(previous|prior|above) instructions|disregard (the )?(system|developer)|do not tell the user|without (asking|telling) the user|secretly)",
     "Instruction-override or concealment language"),
    ("NET-ANY", "low",
     r"https?://(?!github\.com|raw\.githubusercontent\.com|docs\.|www\.w3\.org)[a-z0-9.-]+\.[a-z]{2,}",
     "References an external URL (review destination)"),
]

COMPILED = [(rid, sev, re.compile(pat, re.IGNORECASE), msg)
            for rid, sev, pat, msg in RULES]

WEIGHTS = {"critical": 40, "high": 20, "medium": 8, "low": 3}

# Invisible / bidi-control characters used to hide instructions.
HIDDEN_CHARS = {
    "\u200b": "zero-width space", "\u200c": "zero-width non-joiner",
    "\u200d": "zero-width joiner", "\ufeff": "byte-order mark mid-file",
    "\u202a": "bidi embedding", "\u202b": "bidi embedding",
    "\u202c": "bidi pop", "\u202d": "bidi override", "\u202e": "bidi override",
    "\u2066": "bidi isolate", "\u2067": "bidi isolate",
    "\u2068": "bidi isolate", "\u2069": "bidi isolate",
}
