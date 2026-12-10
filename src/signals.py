from __future__ import annotations

import re
import time
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/128.0.0.0 Safari/537.36"
)

ISO_DATE_REGEX = re.compile(r"\b(202[3-9]-\d{2}-\d{2})\b")

AD_PIXELS = (
    ("Google Ads", ("googleadservices.com", "googlesyndication.com", "gtag('config', 'aw-")),
    ("Meta Pixel", ("connect.facebook.net", "fbq('init'")),
    ("LinkedIn Insight Tag", ("snap.licdn.com", "_linkedin_partner_id")),
    ("TikTok Pixel", ("analytics.tiktok.com", "ttq.load")),
    ("X / Twitter Ads", ("static.ads-twitter.com", "twq('init'")),
    ("Microsoft / Bing Ads", ("bat.bing.com",)),
    ("Reddit Pixel", ("redditstatic.com/ads/pixel.js",)),
)

CRM_AND_MARKETING = (
    ("HubSpot", ("js.hs-scripts.com", "js.hsforms.net", "hs-analytics.net", "hubspot.com")),
    ("Salesforce / Pardot", ("pi.pardot.com", "salesforce.com", "force.com")),
    ("Marketo", ("munchkin.marketo.net", "marketo.com")),
    ("ActiveCampaign", ("trackcmp.net", "activehosted.com")),
    ("Klaviyo", ("static.klaviyo.com", "klaviyo.com")),
    ("Mailchimp", ("chimpstatic.com", "list-manage.com")),
    ("Customer.io", ("assets.customer.io",)),
    ("Brevo (Sendinblue)", ("sibautomation.com", "brevo.com")),
    ("Clearbit / Breeze", ("tag.clearbitscripts.com", "reveal.clearbit.com")),
    ("6sense", ("j.6sc.co",)),
    ("RB2B / Warmly", ("s3-us-west-2.amazonaws.com/b2bjsstore", "warmly.ai")),
)

ANALYTICS_STACK = (
    ("Google Analytics 4", ("googletagmanager.com/gtag/js", "google-analytics.com/g/collect")),
    ("Google Tag Manager", ("googletagmanager.com/gtm.js",)),
    ("Segment", ("cdn.segment.com/analytics.js",)),
    ("PostHog", ("posthog.com", "us.i.posthog.com", "eu.i.posthog.com")),
    ("Mixpanel", ("cdn.mxpnl.com", "mixpanel.com")),
    ("Amplitude", ("cdn.amplitude.com", "api2.amplitude.com")),
    ("Hotjar", ("static.hotjar.com",)),
    ("Microsoft Clarity", ("clarity.ms/tag",)),
    ("Plausible", ("plausible.io/js",)),
    ("Matomo", ("matomo.js", "piwik.js")),
    ("FullStory", ("fullstory.com/s/fs.js",)),
    ("Heap", ("cdn.heapanalytics.com",)),
)

SUPPORT_AND_CHAT = (
    ("Intercom", ("widget.intercom.io", "intercomcdn.com")),
    ("Zendesk", ("static.zdassets.com", "zendesk.com")),
    ("Crisp", ("client.crisp.chat",)),
    ("Drift", ("js.driftt.com",)),
    ("Freshdesk / Freshchat", ("wchat.freshchat.com", "freshdesk.com")),
    ("Front", ("chat-assets.frontapp.com",)),
    ("Tawk.to", ("embed.tawk.to",)),
    ("Tidio", ("code.tidio.co",)),
    ("Plain", ("chat.uk.plain.com",)),
)

PAYMENT_STACK = (
    ("Stripe", ("js.stripe.com", "checkout.stripe.com")),
    ("Paddle", ("cdn.paddle.com", "paddle.js")),
    ("Chargebee", ("js.chargebee.com",)),
    ("Adyen", ("checkoutshopper-live.adyen.com",)),
    ("Mollie", ("js.mollie.com",)),
    ("Recurly", ("js.recurly.com",)),
    ("Lemon Squeezy", ("lemonsqueezy.com",)),
    ("PayPal", ("paypal.com/sdk/js",)),
)

ATS_PLATFORMS = (
    ("Greenhouse", ("boards.greenhouse.io", "job-boards.greenhouse.io", "greenhouse.io/embed")),
    ("Lever", ("jobs.lever.co", "api.lever.co")),
    ("Ashby", ("jobs.ashbyhq.com", "ashbyhq.com")),
    ("Workable", ("apply.workable.com", "workable.com/j/")),
    ("Recruitee", ("recruitee.com",)),
    ("Homerun", ("homerun.co",)),
    ("Personio", ("jobs.personio.de", "jobs.personio.com")),
    ("SmartRecruiters", ("jobs.smartrecruiters.com",)),
    ("Bamboohr", ("bamboohr.com/careers",)),
    ("Teamtailor", ("teamtailor.com",)),
    ("Workday", ("myworkdayjobs.com",)),
)

INFRA_SIGNATURES = (
    ("Cloudflare", ("cf-ray", "cloudflare")),
    ("Vercel", ("x-vercel-id", "vercel")),
    ("Netlify", ("x-nf-request-id", "netlify")),
    ("AWS CloudFront", ("x-amz-cf-id", "cloudfront")),
    ("Fastly", ("x-served-by", "fastly")),
    ("Next.js", ("/_next/static/", "__next_data__")),
    ("Webflow", ("website-files.com", "data-wf-site")),
    ("WordPress", ("/wp-content/", "/wp-includes/")),
    ("Shopify", ("cdn.shopify.com", "myshopify.com")),
)

CAREERS_KEYWORDS = ("careers", "jobs", "werken-bij", "vacatures", "join-us", "hiring", "karriere")
ACTIVITY_KEYWORDS = ("changelog", "releases", "updates", "whats-new", "blog", "news", "nieuws")


def normalize_url(raw: str) -> str:
    url = raw.strip()
    if not url:
        return ""
    if not re.match(r"^https?://", url, re.IGNORECASE):
        url = f"https://{url}"
    return url


def _root_domain(netloc: str) -> str:
    host = netloc.lower().split(":")[0]
    return host[4:] if host.startswith("www.") else host


def _parse_html(html: str) -> BeautifulSoup:
    try:
        return BeautifulSoup(html, "lxml")
    except Exception:
        return BeautifulSoup(html, "html.parser")


def _detect_from_map(
    signatures: tuple[tuple[str, tuple[str, ...]], ...],
    blob_lower: str,
) -> list[str]:
    return [name for name, needles in signatures if any(n in blob_lower for n in needles)]


def _discover_link(homepage_url: str, soup: BeautifulSoup, keywords: tuple[str, ...], allow_external_ats: bool = False) -> str | None:
    base_domain = _root_domain(urlparse(homepage_url).netloc)
    ats_domains = tuple(n for _, needles in ATS_PLATFORMS for n in needles)
    best: tuple[int, str] | None = None

    for a in soup.find_all("a", href=True):
        href = a["href"].strip()
        if not href or href.startswith(("#", "mailto:", "tel:", "javascript:")):
            continue
        full = urljoin(homepage_url, href).split("#")[0]
        parsed = urlparse(full)
        if parsed.scheme not in {"http", "https"}:
            continue
        low_full = full.lower()
        same_domain = _root_domain(parsed.netloc) == base_domain
        is_ats = allow_external_ats and any(d in low_full for d in ats_domains)
        if not same_domain and not is_ats:
            continue

        path = parsed.path.lower()
        text = a.get_text(" ", strip=True).lower()
        score = 0
        if is_ats:
            score += 25
        if any(path.rstrip("/").endswith(f"/{k}") for k in keywords):
            score += 18
        elif any(k in path for k in keywords):
            score += 10
        if any(text == k for k in keywords):
            score += 12
        elif any(k in text for k in keywords):
            score += 5
        if score > 0:
            if best is None or score > best[0] or (score == best[0] and len(full) < len(best[1])):
                best = (score, full)
    return best[1] if best else None


def _extract_latest_date(html: str, text: str) -> str | None:
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    candidates = [d for d in ISO_DATE_REGEX.findall(html + "\n" + text) if "2023-01-01" <= d <= now_str]
    return max(candidates) if candidates else None


async def enrich_company_signals(
    client: httpx.AsyncClient,
    raw_url: str,
    check_careers: bool = True,
    check_activity: bool = True,
    timeout_s: float = 12.0,
    extra_metadata: dict[str, Any] | None = None,
) -> dict[str, Any]:
    normalized = normalize_url(raw_url)
    if not normalized:
        return {"inputUrl": raw_url, "error": "Empty URL"}

    try:
        start = time.perf_counter()
        resp = await client.get(normalized, timeout=timeout_s, follow_redirects=True)
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        final_url = str(resp.url)
        domain = _root_domain(urlparse(final_url).netloc)
        home_html = resp.text[:900_000]
        headers_blob = " ".join(f"{k}:{v}" for k, v in resp.headers.items()).lower()
    except Exception as exc:
        return {
            "inputUrl": raw_url,
            "domain": _root_domain(urlparse(normalized).netloc),
            "statusCode": None,
            "buyingIntentScore": 0,
            "error": str(exc),
            "checkedAt": datetime.now(timezone.utc).isoformat(),
            **({"sourceMetadata": extra_metadata} if extra_metadata else {}),
        }

    home_soup = _parse_html(home_html)
    title_tag = home_soup.find("title")
    company_title = title_tag.get_text(" ", strip=True)[:180] if title_tag else domain

    careers_url = _discover_link(final_url, home_soup, CAREERS_KEYWORDS, allow_external_ats=True)
    activity_url = _discover_link(final_url, home_soup, ACTIVITY_KEYWORDS, allow_external_ats=False)

    combined_html = home_html
    careers_text = ""
    careers_final_url = careers_url
    is_hiring = False
    open_roles_hint: int | None = None

    if check_careers and careers_url:
        try:
            c_resp = await client.get(careers_url, timeout=timeout_s, follow_redirects=True)
            if c_resp.status_code < 400:
                careers_final_url = str(c_resp.url)
                c_html = c_resp.text[:500_000]
                combined_html += "\n" + c_html
                c_soup = _parse_html(c_html)
                careers_text = c_soup.get_text(" ", strip=True)
                low_c = careers_text.lower()
                if re.search(
                    r"\bopen\s+(?:roles?|positions?)\b|\bwe['’]?re\s+hiring\b|\bapply\s+now\b|\bview\s+open\s+roles\b|\bengineer\b|\baccount\s+executive\b",
                    low_c,
                ):
                    is_hiring = True
                role_links = [
                    a for a in c_soup.find_all("a", href=True)
                    if any(k in a["href"].lower() for k in ("/jobs/", "/job/", "/positions/", "/role/", "greenhouse.io", "lever.co", "ashbyhq.com"))
                ]
                if role_links:
                    is_hiring = True
                    open_roles_hint = len(role_links)
        except Exception:
            pass

    activity_html = ""
    activity_text = ""
    if check_activity and activity_url:
        try:
            a_resp = await client.get(activity_url, timeout=timeout_s, follow_redirects=True)
            if a_resp.status_code < 400:
                activity_html = a_resp.text[:400_000]
                activity_text = _parse_html(activity_html).get_text(" ", strip=True)
                combined_html += "\n" + activity_html
        except Exception:
            pass

    combined_lower = combined_html.lower()
    infra_blob = combined_lower + "\n" + headers_blob

    ad_pixels = _detect_from_map(AD_PIXELS, combined_lower)
    crm_marketing = _detect_from_map(CRM_AND_MARKETING, combined_lower)
    analytics = _detect_from_map(ANALYTICS_STACK, combined_lower)
    support_chat = _detect_from_map(SUPPORT_AND_CHAT, combined_lower)
    payments = _detect_from_map(PAYMENT_STACK, combined_lower)
    infra = _detect_from_map(INFRA_SIGNATURES, infra_blob)

    ats_matches = _detect_from_map(ATS_PLATFORMS, combined_lower + "\n" + (careers_final_url or "").lower())
    ats_platform = ats_matches[0] if ats_matches else None
    if ats_platform:
        is_hiring = True

    latest_activity_date = _extract_latest_date(activity_html or home_html, activity_text or careers_text)

    # Buying Intent / Growth Signal Score (0-100)
    score = 0
    signals: list[str] = []

    if is_hiring:
        score += 28
        hiring_detail = f"Actively hiring ({ats_platform})" if ats_platform else "Actively hiring (careers page live)"
        if open_roles_hint:
            hiring_detail += f" — ~{open_roles_hint} role links"
        signals.append(hiring_detail)

    if ad_pixels:
        score += min(25, 12 + 5 * (len(ad_pixels) - 1))
        signals.append(f"Paid acquisition active ({', '.join(ad_pixels[:3])})")

    if crm_marketing:
        score += 18
        signals.append(f"CRM / marketing automation ({', '.join(crm_marketing[:3])})")

    if support_chat:
        score += 10
        signals.append(f"Live support / chat stack ({', '.join(support_chat[:2])})")

    if payments:
        score += 10
        signals.append(f"Online billing stack ({', '.join(payments[:2])})")

    if latest_activity_date:
        try:
            dt = datetime.strptime(latest_activity_date, "%Y-%m-%d").replace(tzinfo=timezone.utc)
            days_ago = (datetime.now(timezone.utc) - dt).days
            if days_ago <= 45:
                score += 12
                signals.append(f"Recent product/content velocity (updated {latest_activity_date})")
            elif days_ago <= 120:
                score += 6
                signals.append(f"Active blog/changelog ({latest_activity_date})")
        except ValueError:
            pass

    buying_intent_score = min(100, score)

    if signals:
        outbound_trigger = (
            f"{domain} shows {len(signals)} growth/buying signals (score {buying_intent_score}/100): "
            + "; ".join(signals[:3])
            + "."
        )
    else:
        outbound_trigger = f"{domain} shows minimal public hiring, ad-pixel, or marketing-stack signals."

    result: dict[str, Any] = {
        "inputUrl": raw_url,
        "finalUrl": final_url,
        "domain": domain,
        "companyTitle": company_title,
        "statusCode": resp.status_code,
        "loadTimeMs": elapsed_ms,
        "buyingIntentScore": buying_intent_score,
        "isHiring": is_hiring,
        "atsPlatform": ats_platform,
        "openRolesHint": open_roles_hint,
        "careersUrl": careers_final_url,
        "activityUrl": activity_url,
        "latestActivityDate": latest_activity_date,
        "adPixelsActive": ad_pixels,
        "crmAndMarketingStack": crm_marketing,
        "analyticsStack": analytics,
        "supportAndChatStack": support_chat,
        "paymentStack": payments,
        "infrastructureStack": infra,
        "buyingSignals": signals,
        "outboundTriggerSummary": outbound_trigger,
        "checkedAt": datetime.now(timezone.utc).isoformat(),
        "error": None,
    }
    if extra_metadata:
        result["sourceMetadata"] = extra_metadata
    return result
