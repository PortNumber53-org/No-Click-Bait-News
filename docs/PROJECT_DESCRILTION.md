# No-Click-Bait-News

## Goal

No-Click-Bait-News is a news reader that rewrites publisher articles into clear, factual summaries without clickbait and labels possible bias. Readers get an infinite feed, blind comparisons of AI rewrites, and simple reading plans on web and Android. It is for people who want fast context without sensational headlines or tracking-heavy feeds.

## Existing Features

- Infinite-scroll news feed with category filters (Technology, Science, Business, Health, Sports, World), pull-to-refresh, shimmer loading, dark mode, and Material 3 mobile UI.

- Hourly crawler that reads 17 public RSS feeds, interleaves entries round-robin, deduplicates by source URL, fetches full content with TinyFish, and queues rewrites durably in PostgreSQL.

- Multi-provider rewrite pipeline with parallel models, per-provider 429 cooldown breakers, retry limits, rate limiting, and support for free providers (Kilo Gateway by default, optional AI Horde) plus keyed providers through environment variables.

- Blind rewrite comparison and voting views when two or more models produce versions.

- AI bias checks with labels shown to all readers and explanations available on paid plans (five explanation unlocks per day on Free).

- User accounts with JWT auth, remember-login sessions, account deletion endpoint and web page, and public privacy, terms, support, and delete-account pages.

- Reader-submitted URLs: users can submit a link, get it fetched and rewritten, and see it later in a private "My URLs" page.

- Subscription tiers with Stripe Checkout and billing portal: Free (one selected article per category each day), 60 Reads ($9.99/month), and Unlimited ($14/month), with seven-day reusable article grants and monthly quota tracking.

- Grounded article images selected from publisher RSS and article images, with unapproved URLs discarded.

- React web app behind a Cloudflare Worker proxy, plus a Flutter Android app (version 1.4.0) with local cache for active article grants, reader settings, and store assets ready for release.

- Go backend with rate limiting, auth middleware, tests, and a documented provider key setup.

## Next Steps

Features to build next to increase value and drive adoption:

1. **Publish the Android app and add iOS**: Finish the Play Store checklist and ship the signed release, then build an iOS client. Mobile push and store presence are the largest adoption levers.

2. **Clear the rewrite backlog**: Add enough provider capacity, adjust crawler intake to match, and prioritize newest articles so every story opens complete with a real category and image. A feed with pending rewrites loses trust.

3. **Saved stories and search**: Let readers bookmark articles and search the archive by topic, source, or keyword. This turns a feed into a daily tool.

4. **Personalized feed and digests**: Add topic and source following, a customizable home feed, and a daily email or push digest. Personalization gives readers a reason to subscribe and return.

5. **Transparency and trust features**: Add a methodology page, source comparison, correction and report links, and fact-check references. Clear methods make bias labels credible.

6. **Listen to summaries**: Offer text-to-speech audio versions of rewritten articles. Audio expands use to commutes and workouts.

7. **Reading history and cross-device sync**: Sync read state, grants, and history between web and mobile. Readers expect continuity across devices.

8. **Guest preview experience**: Let new visitors read a few full stories before signup. This lowers the signup barrier and improves conversion.

9. **Operations dashboard**: Add admin views for crawl health, provider quotas, queue depth, and failed rewrites. This helps keep the feed healthy as traffic grows.
