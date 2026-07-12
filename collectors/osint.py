"""
Vendor Risk Center — OSINT Collector
======================================
Runs an automated security posture assessment against a vendor domain.
Uses only stdlib + requests — no paid API keys required for core functionality.

Sources:
  - SSL/TLS: direct socket inspection
  - DMARC/SPF: raw UDP DNS queries to 8.8.8.8
  - Security headers: HTTP HEAD request
  - Subdomains: crt.sh (certificate transparency logs, free, no key)
  - Breach history: HaveIBeenPwned domain search (free tier, no key for domain search)

Optional (add API keys to config/secrets.yaml to enable):
  - VirusTotal: richer threat intel, malware verdicts
  - SecurityTrails: historical DNS, subdomain enumeration
  - Shodan: exposed services, open ports

Design intent:
  Each check emits a structured CheckResult.
  The runner translates CheckResults → Signal records using the severity engine.
  No signals are written here — collectors just observe and return findings.
"""

import json
import os
import socket
import ssl
import struct
import urllib.request
import urllib.error
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional
import time

import requests

VIRUSTOTAL_API_KEY = os.environ.get("VIRUSTOTAL_API_KEY")


# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------

@dataclass
class CheckResult:
    check_name: str
    passed: bool
    detail: str
    raw: dict = field(default_factory=dict)
    # If this check failed, what signal type should be emitted?
    signal_type_on_fail: Optional[str] = None
    # Extra context passed to severity engine (e.g. days_until_expiry)
    signal_context: dict = field(default_factory=dict)


@dataclass
class OSINTReport:
    domain: str
    scanned_at: datetime
    checks: list[CheckResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def failed_checks(self) -> list[CheckResult]:
        return [c for c in self.checks if not c.passed]

    def passed_checks(self) -> list[CheckResult]:
        return [c for c in self.checks if c.passed]

    def summary(self) -> dict:
        failed = self.failed_checks()
        return {
            "domain": self.domain,
            "scanned_at": self.scanned_at.isoformat(),
            "total_checks": len(self.checks),
            "passed": len(self.passed_checks()),
            "failed": len(failed),
            "errors": len(self.errors),
            "findings": [
                {"check": c.check_name, "detail": c.detail}
                for c in failed
            ],
        }


# ---------------------------------------------------------------------------
# DNS helpers (raw UDP, no dnspython dependency)
# ---------------------------------------------------------------------------

def _dns_txt_query(domain: str, timeout: float = 5.0) -> list[str]:
    """
    Query DNS TXT records via raw UDP. Returns list of TXT string values.
    Falls back to empty list on any error.
    """
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.settimeout(timeout)

        qid = 0x1234
        header = struct.pack("!HHHHHH", qid, 0x0100, 1, 0, 0, 0)
        labels = b""
        for part in domain.encode().split(b"."):
            labels += bytes([len(part)]) + part
        labels += b"\x00"
        question = labels + struct.pack("!HH", 16, 1)  # TXT, IN class

        sock.sendto(header + question, ("8.8.8.8", 53))
        data, _ = sock.recvfrom(4096)
        sock.close()

        # Parse — skip header (12 bytes) + question section
        offset = 12
        while offset < len(data) and data[offset] != 0:
            if data[offset] >= 192:
                offset += 2
                break
            offset += data[offset] + 1
        else:
            offset += 1
        offset += 4  # skip QTYPE + QCLASS

        ancount = struct.unpack("!H", data[6:8])[0]
        results = []
        for _ in range(ancount):
            if offset >= len(data):
                break
            if data[offset] >= 192:
                offset += 2
            else:
                while offset < len(data) and data[offset] != 0:
                    offset += data[offset] + 1
                offset += 1
            if offset + 10 > len(data):
                break
            rtype, rclass, ttl, rdlen = struct.unpack("!HHIH", data[offset:offset + 10])
            offset += 10
            if rtype == 16:  # TXT
                txt = ""
                end = offset + rdlen
                pos = offset
                while pos < end and pos < len(data):
                    slen = data[pos]
                    pos += 1
                    txt += data[pos:pos + slen].decode("utf-8", errors="replace")
                    pos += slen
                results.append(txt)
            offset += rdlen
        return results
    except Exception:
        return []


def _dns_resolve(domain: str) -> Optional[str]:
    """Resolve domain to IP. Returns None on failure."""
    try:
        return socket.gethostbyname(domain)
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Individual checks
# ---------------------------------------------------------------------------

def check_ssl_cert(domain: str) -> CheckResult:
    """
    Inspect TLS certificate: validity, expiry, issuer.
    """
    try:
        ctx = ssl.create_default_context()
        with ctx.wrap_socket(socket.socket(), server_hostname=domain) as s:
            s.settimeout(10)
            s.connect((domain, 443))
            cert = s.getpeercert()

        not_after_str = cert.get("notAfter", "")
        not_after = datetime.strptime(not_after_str, "%b %d %H:%M:%S %Y %Z").replace(
            tzinfo=timezone.utc
        )
        now = datetime.now(timezone.utc)
        days_remaining = (not_after - now).days

        issuer = dict(x[0] for x in cert.get("issuer", []))
        issuer_name = issuer.get("organizationName", "Unknown")

        subject = dict(x[0] for x in cert.get("subject", []))
        cn = subject.get("commonName", domain)

        raw = {
            "expires": not_after_str,
            "days_remaining": days_remaining,
            "issuer": issuer_name,
            "cn": cn,
        }

        if days_remaining <= 0:
            return CheckResult(
                check_name="ssl_cert",
                passed=False,
                detail=f"Certificate EXPIRED {abs(days_remaining)} days ago (issued to {cn})",
                raw=raw,
                signal_type_on_fail="cert_expired",
                signal_context={"days_until_expiry": days_remaining},
            )
        if days_remaining <= 30:
            return CheckResult(
                check_name="ssl_cert",
                passed=False,
                detail=f"Certificate expiring in {days_remaining} days ({not_after_str})",
                raw=raw,
                signal_type_on_fail="cert_expiring",
                signal_context={"days_until_expiry": days_remaining},
            )

        return CheckResult(
            check_name="ssl_cert",
            passed=True,
            detail=f"Valid TLS cert, {days_remaining} days remaining. Issuer: {issuer_name}",
            raw=raw,
        )

    except ssl.SSLCertVerificationError as e:
        return CheckResult(
            check_name="ssl_cert",
            passed=False,
            detail=f"SSL verification failed: {e}",
            signal_type_on_fail="cert_expired",
        )
    except Exception as e:
        return CheckResult(
            check_name="ssl_cert",
            passed=False,
            detail=f"Could not inspect SSL cert: {e}",
        )


def check_dmarc(domain: str) -> CheckResult:
    """
    Check for DMARC policy on _dmarc.<domain>.
    Flags missing policy or weak policy (p=none).
    """
    records = _dns_txt_query(f"_dmarc.{domain}")
    dmarc_records = [r for r in records if r.lower().startswith("v=dmarc1")]

    if not dmarc_records:
        return CheckResult(
            check_name="dmarc",
            passed=False,
            detail=f"No DMARC record found for {domain}. Domain is unprotected against email spoofing.",
            signal_type_on_fail="dmarc_missing",
        )

    record = dmarc_records[0]
    policy = "none"
    for tag in record.split(";"):
        tag = tag.strip()
        if tag.lower().startswith("p="):
            policy = tag.split("=", 1)[1].strip().lower()
            break

    if policy == "none":
        return CheckResult(
            check_name="dmarc",
            passed=False,
            detail=f"DMARC policy is p=none — monitoring only, no enforcement. Spoofing still possible.",
            raw={"record": record, "policy": policy},
            signal_type_on_fail="dmarc_degraded",
        )

    return CheckResult(
        check_name="dmarc",
        passed=True,
        detail=f"DMARC present with p={policy}.",
        raw={"record": record, "policy": policy},
    )


def check_spf(domain: str) -> CheckResult:
    """
    Check for SPF record on domain.
    """
    records = _dns_txt_query(domain)
    spf_records = [r for r in records if r.lower().startswith("v=spf1")]

    if not spf_records:
        return CheckResult(
            check_name="spf",
            passed=False,
            detail=f"No SPF record found for {domain}.",
            signal_type_on_fail="security_headers_weak",
        )

    record = spf_records[0]
    # Check for ~all (softfail) vs -all (hardfail)
    if record.strip().endswith("+all"):
        return CheckResult(
            check_name="spf",
            passed=False,
            detail=f"SPF record ends with +all — allows ANY server to send. Effectively no enforcement.",
            raw={"record": record},
            signal_type_on_fail="dmarc_degraded",
        )

    passed = "-all" in record or "~all" in record
    return CheckResult(
        check_name="spf",
        passed=passed,
        detail=f"SPF record: {record[:120]}",
        raw={"record": record},
        signal_type_on_fail="security_headers_weak" if not passed else None,
    )


def check_security_headers(domain: str) -> CheckResult:
    """
    Check HTTP response for key security headers.
    """
    required_headers = {
        "strict-transport-security": "HSTS missing — HTTPS not enforced",
        "x-content-type-options": "X-Content-Type-Options missing — MIME sniffing possible",
        "x-frame-options": "X-Frame-Options missing — clickjacking possible",
    }

    try:
        resp = requests.get(
            f"https://{domain}",
            timeout=10,
            allow_redirects=True,
            headers={"User-Agent": "SecurityScanner/1.0"},
            verify=True,
        )
        present = {h.lower(): v for h, v in resp.headers.items()}
        missing = [
            msg for header, msg in required_headers.items()
            if header not in present
        ]

        if missing:
            return CheckResult(
                check_name="security_headers",
                passed=False,
                detail=f"Missing headers: {'; '.join(missing)}",
                raw={"missing": missing, "status_code": resp.status_code},
                signal_type_on_fail="security_headers_weak",
            )

        csp = "content-security-policy" in present
        return CheckResult(
            check_name="security_headers",
            passed=True,
            detail=f"Core security headers present. CSP: {'yes' if csp else 'no (not required but recommended)'}",
            raw={"csp": csp, "status_code": resp.status_code},
        )

    except requests.exceptions.SSLError as e:
        return CheckResult(
            check_name="security_headers",
            passed=False,
            detail=f"SSL error fetching {domain}: {e}",
            signal_type_on_fail="cert_expired",
        )
    except Exception as e:
        return CheckResult(
            check_name="security_headers",
            passed=False,
            detail=f"Could not reach {domain}: {e}",
        )


def check_dns_resolves(domain: str) -> CheckResult:
    """Basic reachability — does the domain resolve at all?"""
    ip = _dns_resolve(domain)
    if ip:
        return CheckResult(
            check_name="dns_resolves",
            passed=True,
            detail=f"{domain} resolves to {ip}",
            raw={"ip": ip},
        )
    return CheckResult(
        check_name="dns_resolves",
        passed=False,
        detail=f"{domain} does not resolve — domain may be inactive or mistyped.",
    )


def check_subdomains_crt(domain: str, max_results: int = 20) -> CheckResult:
    """
    Query crt.sh (certificate transparency logs) for known subdomains.
    Free, no API key. Used to understand attack surface breadth.
    """
    try:
        url = f"https://crt.sh/?q=%.{domain}&output=json"
        resp = requests.get(
            url,
            timeout=15,
            headers={"User-Agent": "SecurityScanner/1.0"},
        )
        if resp.status_code != 200:
            return CheckResult(
                check_name="subdomains",
                passed=True,  # Non-blocking
                detail=f"crt.sh returned {resp.status_code} — subdomain enum skipped.",
            )

        entries = resp.json()
        subdomains = set()
        for entry in entries:
            name = entry.get("name_value", "")
            for sub in name.split("\n"):
                sub = sub.strip().lstrip("*.")
                if sub and sub.endswith(domain) and sub != domain:
                    subdomains.add(sub)

        subdomains = sorted(subdomains)[:max_results]

        return CheckResult(
            check_name="subdomains",
            passed=True,
            detail=f"Found {len(subdomains)} subdomains via certificate transparency logs.",
            raw={"subdomains": subdomains, "count": len(subdomains)},
            # Not a failure signal, just surface the data
        )

    except Exception as e:
        return CheckResult(
            check_name="subdomains",
            passed=True,
            detail=f"Subdomain enum skipped: {e}",
        )


def check_breach_hibp(domain: str) -> CheckResult:
    """
    Check HaveIBeenPwned for breaches associated with this domain.
    Free endpoint — no API key required for domain breach check.
    """
    try:
        url = f"https://haveibeenpwned.com/api/v3/breaches"
        resp = requests.get(
            url,
            timeout=10,
            headers={
                "User-Agent": "VendorRiskCenter/1.0",
                "hibp-api-key": "",  # Anonymous — limited but functional for domain filter
            },
            params={"domain": domain},
        )

        if resp.status_code == 401:
            # API key required for full access — fall back to informational
            return CheckResult(
                check_name="breach_history",
                passed=True,
                detail="HIBP API key not configured — breach check skipped. Add key to config/secrets.yaml.",
                raw={"status": "api_key_required"},
            )

        if resp.status_code == 404:
            return CheckResult(
                check_name="breach_history",
                passed=True,
                detail=f"No known breaches found for {domain} in HaveIBeenPwned.",
                raw={"breach_count": 0},
            )

        if resp.status_code == 200:
            breaches = resp.json()
            if not breaches:
                return CheckResult(
                    check_name="breach_history",
                    passed=True,
                    detail=f"No known breaches for {domain}.",
                    raw={"breach_count": 0},
                )

            names = [b.get("Name", "Unknown") for b in breaches[:5]]
            total = len(breaches)
            return CheckResult(
                check_name="breach_history",
                passed=False,
                detail=f"{total} breach(es) found: {', '.join(names)}{'...' if total > 5 else ''}",
                raw={"breach_count": total, "breaches": [b.get("Name") for b in breaches]},
                signal_type_on_fail="breach_disclosed",
            )

        return CheckResult(
            check_name="breach_history",
            passed=True,
            detail=f"HIBP returned {resp.status_code} — skipped.",
        )

    except Exception as e:
        return CheckResult(
            check_name="breach_history",
            passed=True,
            detail=f"Breach check skipped: {e}",
        )


def check_virustotal(domain: str) -> CheckResult:
    """
    Check VirusTotal domain reputation via the v3 API.
    Requires VIRUSTOTAL_API_KEY. Falls back to a passing, non-blocking
    result if the key is not configured.
    """
    if not VIRUSTOTAL_API_KEY:
        return CheckResult(
            check_name="virustotal",
            passed=True,
            detail="VirusTotal API key not configured",
        )

    try:
        resp = requests.get(
            f"https://www.virustotal.com/api/v3/domains/{domain}",
            timeout=10,
            headers={"x-apikey": VIRUSTOTAL_API_KEY},
        )

        if resp.status_code != 200:
            return CheckResult(
                check_name="virustotal",
                passed=True,
                detail=f"VirusTotal returned {resp.status_code} — skipped.",
            )

        attributes = resp.json().get("data", {}).get("attributes", {})
        stats = attributes.get("last_analysis_stats", {})
        malicious = stats.get("malicious", 0)
        suspicious = stats.get("suspicious", 0)
        undetected = stats.get("undetected", 0)
        reputation = attributes.get("reputation", 0)
        last_analysis_date = attributes.get("last_analysis_date")

        raw = {
            "malicious": malicious,
            "suspicious": suspicious,
            "undetected": undetected,
            "reputation": reputation,
            "last_analysis_date": last_analysis_date,
        }

        passed = not (malicious > 0 or reputation < -5)
        detail = (
            f"VirusTotal reputation: {reputation}. "
            f"{malicious} malicious, {suspicious} suspicious vendor(s) flagged this domain."
        )

        return CheckResult(
            check_name="virustotal",
            passed=passed,
            detail=detail,
            raw=raw,
            signal_type_on_fail="posture_degraded" if not passed else None,
        )

    except Exception as e:
        return CheckResult(
            check_name="virustotal",
            passed=True,
            detail=f"VirusTotal check skipped: {e}",
        )


# ---------------------------------------------------------------------------
# Main scanner
# ---------------------------------------------------------------------------

def scan_vendor(domain: str, vendor_name: str = "") -> OSINTReport:
    """
    Run all OSINT checks against a domain.
    Returns an OSINTReport with all check results.
    Does NOT write to the database — caller (runner.py) handles that.
    """
    label = vendor_name or domain
    report = OSINTReport(
        domain=domain,
        scanned_at=datetime.now(timezone.utc),
    )

    checks = [
        ("DNS resolution",     lambda: check_dns_resolves(domain)),
        ("SSL/TLS certificate",lambda: check_ssl_cert(domain)),
        ("DMARC policy",       lambda: check_dmarc(domain)),
        ("SPF record",         lambda: check_spf(domain)),
        ("Security headers",   lambda: check_security_headers(domain)),
        ("Subdomains (crt.sh)",lambda: check_subdomains_crt(domain)),
        ("Breach history",     lambda: check_breach_hibp(domain)),
        ("VirusTotal",          lambda: check_virustotal(domain)),
    ]

    for check_label, fn in checks:
        try:
            result = fn()
            report.checks.append(result)
        except Exception as e:
            report.errors.append(f"{check_label}: unexpected error — {e}")

    return report


# ---------------------------------------------------------------------------
# CLI runner for quick testing
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import sys
    domain = sys.argv[1] if len(sys.argv) > 1 else "salesforce.com"
    print(f"\nScanning {domain}...\n")
    report = scan_vendor(domain)

    print(f"{'CHECK':<25} {'STATUS':<10} DETAIL")
    print("-" * 80)
    for c in report.checks:
        status = "✓ PASS" if c.passed else "✗ FAIL"
        print(f"{c.check_name:<25} {status:<10} {c.detail[:60]}")

    if report.errors:
        print("\nErrors:")
        for e in report.errors:
            print(f"  ! {e}")

    print(f"\nSummary: {len(report.passed_checks())} passed, {len(report.failed_checks())} failed")

    if report.checks:
        sub = next((c for c in report.checks if c.check_name == "subdomains"), None)
        if sub and sub.raw.get("subdomains"):
            print(f"\nSubdomains found ({len(sub.raw['subdomains'])}):")
            for s in sub.raw["subdomains"][:10]:
                print(f"  {s}")
