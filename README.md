# B2B Buying Signals & Tech Stack Enricher

Turn any list of company domains into prioritized **B2B buying-intent leads** — detecting live hiring signals, ATS platforms, active paid ad pixels, CRM/marketing automation, analytics, support chat, payment stacks, and recent product/content velocity in seconds.

Built for **outbound agencies, SDRs, RevOps, Clay tables, Make.com, and n8n**.

---

## What It Detects Per Company Domain
- **Hiring & Growth Signals**: Automatically probes `/careers` or `/jobs` to detect active hiring (`isHiring`), approximate open role count (`openRolesHint`), and ATS platform (`Greenhouse`, `Lever`, `Ashby`, `Workable`, `Recruitee`, `Homerun`, `Personio`, `SmartRecruiters`, `Teamtailor`, `Workday`).
- **Paid Acquisition Signals**: Detects active `Google Ads`, `Meta Pixel`, `LinkedIn Insight Tag`, `TikTok Pixel`, `X Ads`, `Microsoft/Bing Ads`, and `Reddit Pixel`.
- **CRM & Marketing Stack**: Detects `HubSpot`, `Salesforce/Pardot`, `Marketo`, `ActiveCampaign`, `Klaviyo`, `Mailchimp`, `Customer.io`, `Brevo`, `Clearbit`, `6sense`, and `RB2B/Warmly`.
- **Analytics, Support & Payments**: Detects `GA4`, `GTM`, `Segment`, `PostHog`, `Mixpanel`, `Amplitude`, `Hotjar`, `Clarity`, `Intercom`, `Zendesk`, `Crisp`, `Drift`, `Stripe`, `Paddle`, `Chargebee`, `Adyen`, `Mollie`, and more.
- **Velocity & Intent Score**: Probes `/changelog` or `/blog` for `latestActivityDate`, computes a **0–100 `buyingIntentScore`**, and writes a concise **`outboundTriggerSummary`** ready for personalized outreach.

---

## Example Input

```json
{
  "urls": [
    "https://linear.app",
    "https://vercel.com",
    "https://apify.com"
  ],
  "checkCareersPage": true,
  "checkChangelogOrBlog": true,
  "maxConcurrency": 10
}
```

## Pricing (Pay-Per-Event)
Pay only per **`company-signals-enriched`** record pushed to your dataset (zero subscription required).


---

## Free n8n & Make.com Templates + Companion Actors (`gamil-labs`)
- **Free B2B Agency Lead Machine Workflow (n8n + Make.com JSON):** [apify-n8n-make-b2b-templates](https://github.com/gamilalnaqolaa/apify-n8n-make-b2b-templates)
- [**Website Lead Enricher & Redesign Opportunity Auditor**](https://apify.com/gamil-labs/website-lead-enricher-auditor) — Extract ranked business emails, phones, CMS/tech stack, and a 0–100 Opportunity Score.
- [**SaaS Pricing Page Extractor & Competitor Monitor**](https://apify.com/gamil-labs/saas-pricing-intelligence-monitor) — Track competitor pricing tiers, trials, enterprise gates, and SHA-256 price changes.
