"""Tag GitHub-corpus repositories whose owner is a government, military, healthcare, finance or
security organisation, and gather the measures already computed for them.

    python -m study.github_sectors <study/data directory> [--markdown | --tags]

Tags are by owner, from the owner's name and what is publicly known about the organisation; no
repository metadata was fetched for them. NOTES say when the tagged description is not itself an
API of that sector (a sample or test application of the organisation). Prints Markdown.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path
from typing import Any

OWNERS: dict[str, dict[str, str]] = {
    "Government": {
        "GSA": "US General Services Administration",
        "GSA-TTS": "US GSA Technology Transformation Services",
        "ORNL": "Oak Ridge National Laboratory (US DOE)",
        "NatLabRockies": "National Laboratory of the Rockies, formerly NREL (US DOE)",
        "TheMdTF": "Maryland Test Facility (US DHS Science and Technology)",
        "govuk-one-login": "UK Government Digital Service, GOV.UK One Login",
        "hmcts": "UK HM Courts and Tribunals Service",
        "communitiesuk": "UK Ministry of Housing, Communities and Local Government",
        "nationalarchives": "UK National Archives",
        "betagouv": "France, beta.gouv.fr",
        "proconnect-gouv": "France, ProConnect (DINUM)",
        "refugies-info": "France, refugies.info (interministerial delegation for refugees)",
        "italia": "Italy, Developers Italia",
        "pagopa": "Italy, PagoPA S.p.A. (state-owned payments platform)",
        "it-at-m": "City of Munich IT",
        "MinBZK": "Netherlands Ministry of the Interior",
        "Logius-standaarden": "Netherlands, Logius",
        "BRP-API": "Netherlands, Haal Centraal BRP (RvIG)",
        "diggsweden": "Sweden, Agency for Digital Government",
        "island-is": "Iceland, Digital Iceland",
        "swiyu-admin-ch": "Switzerland, federal e-ID (swiyu)",
        "digital-go-jp": "Japan, Digital Agency",
        "HKPC-1967": "Hong Kong Productivity Council (statutory body)",
        "opencadc": "Canadian Astronomy Data Centre (National Research Council Canada)",
        "spbgovbr-vlibras": "Brazil, VLibras (federal government)",
        "eu-digital-identity-wallet": "European Commission, EU Digital Identity Wallet",
        "eu-federation-gateway-service": "EU Federation Gateway Service (COVID-19 apps)",
        "eu-cdse": "Copernicus Data Space Ecosystem (EU / ESA)",
        "EWC-consortium": "EU Digital Identity Wallet Consortium (EU large-scale pilot)",
        "nobid-consortium": "NOBID consortium (EU large-scale pilot, wallet payments)",
        "mosip": "MOSIP, national ID platform used by governments (not itself a government body)",
    },
    "Military": {
        "NSWC-Crane": "Naval Surface Warfare Center Crane (US Navy)",
    },
    "Healthcare": {
        "gematik": "gematik, German national agency for digital health",
        "med-united": "med-united, German healthcare IT community",
        "HealthIntersections": "Health Intersections (FHIR)",
        "informatici": "Informatici Senza Frontiere, Open Hospital",
        "tidepool-org": "Tidepool (diabetes data)",
        "elexis": "Elexis (Swiss medical practice software)",
        "UMEssen": "University Medicine Essen",
        "bihealth": "Berlin Institute of Health",
        "varfish-org": "VarFish (clinical variant analysis, BIH)",
        "cdisc-org": "CDISC (clinical data standards)",
        "aignostics": "Aignostics (pathology)",
        "cytomine": "Cytomine (digital pathology)",
        "openregulatory": "OpenRegulatory (medical device regulation)",
        "uc-cdis": "University of Chicago Center for Translational Data Science (biomedical data)",
        "DataBiosphere": "Data Biosphere (biomedical data, Broad Institute)",
        "Sage-Bionetworks": "Sage Bionetworks (biomedical research)",
        "rvohealth": "RVO Health",
    },
    "Finance": {
        "Adyen": "Adyen",
        "revolut-engineering": "Revolut",
        "enablebanking": "Enable Banking (open banking)",
        "finlabsuk": "Finlabs UK (open banking)",
        "interledger": "Interledger Foundation (payments)",
        "formancehq": "Formance (financial ledger)",
        "LerianStudio": "Lerian (banking ledger)",
        "checkmarble": "Marble (fraud and AML for financial institutions)",
        "AbacatePay": "AbacatePay (payments)",
        "Snaplii-Inc": "Snaplii (payments)",
        "mugraph-payments": "Mugraph (payments)",
        "databolsahq": "DataBolsa (market and credit data)",
        "finternet-io": "Finternet",
        "QuantConnect": "QuantConnect (trading)",
        "ynab": "YNAB (personal finance)",
        "guidewire-oss": "Guidewire (insurance software)",
        "stellar": "Stellar Development Foundation (payments network)",
        "lightsparkdev": "Lightspark (Bitcoin payments)",
        "Kucoin": "KuCoin (crypto exchange)",
        "jup-ag": "Jupiter (crypto exchange)",
        "1inch": "1inch (crypto exchange)",
        "trezor": "Trezor (crypto wallet)",
        "tonkeeper": "Tonkeeper (crypto wallet)",
    },
    "Security": {
        "snyk": "Snyk",
        "checkmarx-ts": "Checkmarx",
        "mend": "Mend.io",
        "PaloAltoNetworks": "Palo Alto Networks",
        "Security-Onion-Solutions": "Security Onion Solutions",
        "RedHatProductSecurity": "Red Hat Product Security",
        "secunet-AG": "secunet Security Networks",
        "MISP": "MISP (threat intelligence)",
        "IntelligenceX": "Intelligence X",
        "caido": "Caido (web security testing)",
        "chaitin": "Chaitin Tech",
        "DarkNavySecurity": "DarkNavy (security research)",
        "practisec": "PractiSec (security training)",
        "CycloneDX": "OWASP CycloneDX",
        "guacsec": "GUAC (OpenSSF supply chain security)",
        "alpha-omega-security": "OpenSSF Alpha-Omega",
        "cbomkit": "CBOMkit (cryptography inventory)",
        "confidential-containers": "Confidential Containers (CNCF)",
        "fortanix": "Fortanix",
        "Cosmian": "Cosmian (encryption)",
        "opentdf": "OpenTDF (data encryption)",
        "Keyfactor": "Keyfactor (PKI)",
        "Devolutions": "Devolutions (privileged access)",
        "strongdm": "StrongDM (access)",
        "pomerium": "Pomerium (identity-aware proxy)",
        "hoophq": "hoop.dev (access gateway)",
        "spiffe": "SPIFFE (CNCF workload identity)",
        "openid": "OpenID Foundation",
        "decentralized-identity": "Decentralized Identity Foundation",
        "hyperledger-identus": "Hyperledger Identus (identity)",
        "zitadel": "ZITADEL (identity)",
        "teamhanko": "Hanko (passkeys)",
        "persona-id": "Persona (identity verification)",
        "descope-sample-apps": "Descope (authentication), sample apps",
        "ferriskey": "FerrisKey (identity)",
        "Abblix": "Abblix (OpenID Connect)",
        "FriendlyCaptcha": "Friendly Captcha",
        "fingerprintjs": "Fingerprint (fraud detection)",
        "seontechnologies": "SEON (fraud prevention)",
    },
}
NOTES = {
    "rvohealth/psychic": "a web framework's test application, not a health API",
    "seontechnologies/playwright-utils": "a test utility's sample application",
    "guidewire-oss/fern-platform": "a test-reporting platform, not an insurance API",
    "HKPC-1967/spring-ant": "a Spring application template",
    "ORNL/flowcept": "workflow provenance software",
    "NatLabRockies/torc": "workflow software",
    "descope-sample-apps": "sample application",
}
# Owners whose name suggests one of the sectors but that could not be identified as such an
# organisation without fetching metadata. Not tagged.
UNIDENTIFIED = [
    "Vigil-SOC",
    "kontext-security",
    "GuardianWAF",
    "IronSecCo",
    "opendefender",
    "sslboard",
    "NHID-Clinical",
    "aetna000",
    "VTB-LINK",
    "nexi-lab",
    "GMWalletApp",
    "finmap-org",
    "EUDIPLO",
    "au-research",
    "Dstack-TEE",
]
# Organisations in a neighbouring sector, not tagged: billing software, blockchain platforms,
# public research and transport bodies outside the five sectors.
NEIGHBOURS = [
    "getlago",
    "useautumn",
    "cardano-foundation",
    "celo-org",
    "solana-foundation",
    "ethereum",
    "hiero-ledger",
    "hashgraph",
    "MystenLabs",
    "SchweizerischeBundesbahnen",
    "UnionInternationalCheminsdeFer",
    "DiamondLightSource",
    "ddbj",
    "ITISFoundation",
]
SECTOR_OF = {owner: sector for sector, owners in OWNERS.items() for owner in owners}


def read(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text().splitlines() if line]


def tagged(data: Path) -> list[dict[str, Any]]:
    manifest = read(data / "github-manifest.jsonl")
    measures = {r["repo"]: r for r in read(data / "github-pool-measures.jsonl")}
    sample = {
        repo for repos in json.loads((data / "github-sample.json").read_text()).values() for repo in repos
    }
    resolve: dict[str, dict[str, Any]] = defaultdict(dict)
    for row in read(data / "github-resolve.jsonl"):
        resolve[row["repo"]][row["tool"]] = row
    codegen = {r["repo"]: r for r in read(data / "github-codegen.jsonl")}
    attribution: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in read(data / "github-attribution.jsonl"):
        attribution[row["repo"]].append(row)
    rows = []
    for entry in manifest:
        owner = entry["repo"].split("/")[0]
        if owner not in SECTOR_OF:
            continue
        rows.append(
            {
                "repo": entry["repo"],
                "sector": SECTOR_OF[owner],
                "organisation": OWNERS[SECTOR_OF[owner]][owner],
                "note": NOTES.get(entry["repo"]) or NOTES.get(owner),
                "stars": entry["stars"],
                "oas": entry["oas"],
                "files": len(entry["files"]),
                "pool": measures.get(entry["repo"]),
                "in_sample": entry["repo"] in sample,
                "resolve": resolve.get(entry["repo"]),
                "codegen": codegen.get(entry["repo"]),
                "attribution": attribution.get(entry["repo"], []),
            }
        )
    return sorted(rows, key=lambda r: (list(OWNERS).index(r["sector"]), r["repo"].lower()))


LABELS = {
    "nullable": "nullable",
    "type_array_with_null": "type array with null",
    "const": "const",
    "oneof": "oneOf",
    "discriminator": "discriminator",
    "ref_with_constraint_siblings": "$ref with siblings",
    "prefix_items": "prefixItems",
    "id": "$id",
}


def markdown(rows: list[dict[str, Any]]) -> str:
    from study.report import table

    lines = []
    for row in rows:
        pool = row["pool"] or {}
        used = (
            ", ".join(label for key, label in LABELS.items() if (pool.get("constructs") or {}).get(key))
            or "none"
        )
        counts = pool.get("examples") or {}
        evaluated = counts.get("valid", 0) + counts.get("invalid", 0)
        rejected = f"{counts.get('invalid', 0)} of {evaluated}" if evaluated else "no examples"
        lines.append(
            [
                f"`{row['repo']}`",
                row["sector"],
                row["organisation"] + (f" ({row['note']})" if row["note"] else ""),
                row["stars"],
                row["oas"],
                row["files"],
                used,
                rejected,
                "yes" if row["in_sample"] else "no",
            ]
        )
    return table(
        [
            "Repository",
            "Sector",
            "Organisation",
            "Stars",
            "OAS",
            "Files",
            "Constructs (measure 1)",
            "Examples rejected (measure 2)",
            "In the 90-description sample",
        ],
        lines,
    )


def uses(row: dict[str, Any], construct: str) -> bool:
    return bool(((row["pool"] or {}).get("constructs") or {}).get(construct))


def summary(rows: list[dict[str, Any]]) -> str:
    from study.report import table

    lines = []
    for sector in OWNERS:
        group = [r for r in rows if r["sector"] == sector]
        counts = [(r["pool"] or {}).get("examples") or {} for r in group]
        evaluated = [c.get("valid", 0) + c.get("invalid", 0) for c in counts]
        with_examples = [c for c, n in zip(counts, evaluated, strict=True) if n]
        v31 = [r for r in group if r["oas"].startswith("3.1")]
        lines.append(
            [
                sector,
                len(group),
                f"{len(v31)} of {len(group)}",
                f"{sum(r['files'] > 1 for r in group)} of {len(group)}",
                f"{sum(1 for r in v31 if uses(r, 'nullable'))} of {len(v31)}",
                f"{sum(c.get('invalid', 0) for c in counts)} of {sum(evaluated)}",
                f"{sum(1 for c in with_examples if c.get('invalid'))} of {len(with_examples)}",
                sum(r["in_sample"] for r in group),
            ]
        )
    return table(
        [
            "Sector",
            "Repositories",
            "OAS 3.1",
            "Multi-file",
            "3.1 descriptions using nullable",
            "Examples rejected by their own schema",
            "Descriptions with a rejected example",
            "In the sample",
        ],
        lines,
    )


def main() -> None:
    rows = tagged(Path(sys.argv[1]))
    if sys.argv[2:] == ["--markdown"]:
        print(summary(rows) + "\n\n" + markdown(rows))
        return
    if sys.argv[2:] == ["--tags"]:
        for row in rows:
            print(json.dumps({k: row[k] for k in ("repo", "sector", "organisation", "note")}))
        return
    for row in rows:
        print(json.dumps(row))


if __name__ == "__main__":
    main()
