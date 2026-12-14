# Project Brief: Voice layer for government forms

Dec 8, 2026 · @nir

## Summary

We are building a voice layer that any government portal can add to its forms with one line of code. A worker taps one big mic button, speaks in their own language, and the form is read aloud, answered by voice, filled correctly in English and read back before submit. It runs on Bhashini end to end.

**Pitch line:** Chatbots tell you how to fill the form. This fills it with you.

**Built for:** the Bhashini (Digital India Bhashini Division, MeitY) internship. Working demo by 12 Dec 2026, application by 15 Dec 2026.

## The real problem

Most workers who only know their own language cannot fill government forms themselves, so they pay someone else to do it, and errors made on their behalf cost them their benefits. Government forms are mostly in English, yet only 10.6% of Indians speak English and 56% do not have Hindi as their first language ([Census 2011](https://en.wikipedia.org/wiki/Multilingualism_in_India)).

**People can use a phone, not a form.** 86.5% of people aged 15+ can use a mobile phone, but only 43.4% can send an email ([NSO CAMS 2022-23](https://theprint.in/india/50-of-indias-internet-users-dont-know-how-to-send-email-a-third-know-online-banking-govt-survey/2308129)). A web form needs the second skill.

**So someone else fills it.** Over 80% of e-Shram registrations were assisted at Common Service Centres (CSCs); only 19% were self-registered ([India Forum, citing IndiaSpend](https://www.theindiaforum.in/forum/registered-not-reached-why-indias-welfare-schemes-informal-workers-fall-short)).

**That route costs money and time.** In a Jharkhand study ([India Forum, 2022](https://www.theindiaforum.in/article/common-service-centres-emperor-s-new-clothes)):

- 71% were overcharged for certificates, paying ₹101 on average against a ₹30 fee.
- Each application took 2 to 5 hours.
- 37% had to come back on another day.
- Only 22% had ever seen the official list of fees.

**And errors block payments.** Spelling mismatches with Aadhaar caused 36% of Aadhaar and bank payment failures ([Dvara Research](https://dvararesearch.com/wp-content/uploads/2024/01/State-of-Exclusion-Delivery-of-Government-to-Citizen-Cash-Transfers-in-India.pdf)). The citizen usually cannot read what was typed in their name.

**The scale is large.** There are 50 crore Ayushman cards ([AIR](https://newsonair.gov.in/ab-pm-jay-achieves-historic-milestone-of-50-crore-ayushman-cards-reinforcing-indias-commitment-to-universal-health-coverage/)) and 31.9 crore e-Shram registrations ([Organiser](https://organiser.org/2026/08/29/377578/bharat/five-years-of-e-shram-31-89-crore-unorganised-workers-join-indias-digital-social-security-net/)), and each starts with a form. Our own estimate of adults who are online but cannot comfortably fill a web form is about 30 crore, within a range of 15 to 60 crore. This is our calculation from CAMS data, not a sourced figure.

## Who it targets

The end user is a worker or labourer who speaks only their native language. The first person to use the tool day to day is the CSC operator who assists them, because that is where most forms are filled today.

| Who | Role | What they need |
| --- | --- | --- |
| Worker or labourer | End user, answers the questions | To answer in their own language and hear back exactly what was submitted in their name |
| CSC operator | First user (stage 1) | Faster, error-free filling; the citizen speaks directly instead of the operator relaying |
| Citizen at home with a smartphone | Later user (stage 2) | To apply without a trip, a fee or an agent |
| Portal owner or form creator | Adopts the tool | Multilingual voice access added with one line of code, in line with GIGW 3.0 |

The best-fit portals are e-Shram (already on Bhashini), Ayushman Bharat and Vay Vandana (elderly users), and PM-KISAN (rural, mostly non-English).

## What we provide

We provide a drop-in script that turns an existing English web form into a spoken conversation in the user's language, without a chat window. The form itself stays the same; the tool fills its real fields.

1. **One-line install.** The portal adds a single script tag to its form page.
2. **One button to start.** A large mic button appears, its label rotating through Indian scripts so anyone recognises their own.
3. **Language detected from speech.** The user taps and says anything. Bhashini spoken language identification picks the language. If that fails, the tool falls back to the browser language, a region the creator set, and then language chips written in native scripts.
4. **Questions read aloud.** Each field is spoken in the detected language.
5. **Answers spoken, cleaned and filled.** The tool turns speech into valid values: names spelled in English, dates, phone numbers, and the right dropdown option. It writes them into the real form fields.
6. **Read back before submit.** Every answer is read back in the user's language for a yes or no. Nothing is submitted without confirmation.

**What it does not solve:** eKYC failures, missing documents and servers that are down. It fixes the filling step and wrong data entered on someone's behalf.

## Why Bhashini, and what already exists

No existing tool combines a creator-embedded widget, Bhashini, language detection from speech and a read-back step. Each competitor has one or two of these.

| Tool | What it does | What it lacks |
| --- | --- | --- |
| [AwaazForm](https://github.com/shagunmishra1205/awaazform) | Fills Google Forms and documents by voice in 12+ Indian languages, with read-back | User-side only; not Bhashini; no accuracy numbers |
| [Form Saathi](https://github.com/DeathsDen/form-saathi) | Reads Google Form questions aloud in 11 languages, returns a pre-filled form | User-side Streamlit app; built on Sarvam AI, not Bhashini |
| [FormBharo](https://arxiv.org/pdf/2608.06027) (ARTPARK, IISc) | Phone-call agent that fills an enrolment form | Phone only, Hindi only |
| [TypelessForm](https://typelessform.com/) | One script tag on any form; one spoken sentence fills every field | No questions read aloud; Indian languages not listed; not Bhashini |
| Kisan e-Mitra (PM-KISAN) | Government voice chatbot answering PM-KISAN questions | Answers questions; does not fill forms |

**Why it fits Bhashini:**

- Bhashini already offers [spoken language identification](https://dibd-bhashini.gitbook.io/bhashini-apis/audio-language-detection-compute-call/request-payload) for 12 languages; no form tool uses it.
- e-Shram already uses Bhashini for 22 languages, so the demo portal is a natural fit.
- [GIGW 3.0](https://www.digit.in/features/general/what-is-gigw-3-0-indian-govts-design-guidelines-for-official-websites-and-apps.html) asks government sites to meet WCAG 2.1 AA and offer Indian-language content. A drop-in script helps portals meet that in a day.
- The internship's Emerging Technologies track names speech recognition directly ([DIBD notice](https://dic.gov.in/jobs/announcement-of-internship-programme-dibd/)).

## Scope and roadmap

The 4-day build proves the core loop on one realistic form; everything else is roadmap.

**MVP, by 12 Dec 2026:** a mock e-Shram registration page; Hindi, Telugu and Tamil; a FastAPI backend calling Bhashini APIs; the embeddable script; the read-back step; and a small accuracy benchmark per language.

**Roadmap:**

1. Any portal: auto-read the fields of any HTML form.
2. A "voice link" for Google Forms, since Google and Microsoft Forms do not let creators add scripts for respondents.
3. Scheme eligibility explained by voice before the form.
4. Spoken document checklists.
5. Application status checks by voice.
6. A WhatsApp version.

The full product requirements are in the [PRD](<PRD Voice layer for government forms (MVP).md>).

## Sources

Full sourced research: [Voice form-filling in Indian languages: what already exists](https://claude.ai/artifact/RSBPzj9Nap2cXB8eoccLw9). Figures marked as our estimate are calculations, not sourced numbers.
