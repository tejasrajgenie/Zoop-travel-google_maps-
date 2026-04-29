# Zoop — AI-Powered Travel Planning Platform: Full Context & Plan

> **Platform Name:** Zoop  
> **Purpose:** Next-generation AI-powered travel planning platform — conversational, personalised, end-to-end booking with FalconPay integrated as the payment gateway.  
> **Note:** FalconPay is used solely as the payment gateway provider, not the platform owner.

---

## 1. Executive Summary

Zoop revolutionises how users discover, plan, and book travel by combining a multi-agent AI architecture with seamless payment processing via FalconPay. It delivers personalised, conversational, and end-to-end travel planning for global users.

### Technology Stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14 App Router, React, Tailwind CSS, CopilotKit (AG-UI) |
| AI Orchestration | Mastra AI (TypeScript-native agent framework) |
| LLM Integration | Google Gemini models via Vercel AI SDK |
| Primary LLM | Gemini 1.5 Flash / 2.0 Flash |
| Secondary LLM | DeepSeek V3 (cost-sensitive structured tasks) |
| Flights | Skyscanner / Amadeus |
| Hotels | Booking.com / Expedia EPS Rapid / Hotelbeds |
| Experiences | Viator / GetYourGuide / Tiqets |
| Mapping & Routing | Google Maps / OpenRouteService / Geoapify |
| Payment | FalconPay (multi-currency: USD, EUR, NGN, and others) |
| Database | PostgreSQL (or Vercel Postgres) |
| Vector Store (RAG) | Couchbase / pgvector |

### Core Innovation
A **Centralised Orchestration Agent (COA)** coordinates **six specialist agents** to decompose complex user requests, delegate tasks, and synthesise coherent travel plans. A durable **Human-in-the-Loop (HITL)** workflow ensures user control. Real-time streaming via **AG-UI** provides a responsive, interactive frontend.

### Strategic Recommendations
- Prioritise seamless FalconPay payment integration as the primary trust anchor
- Adopt a phased MVP approach — start with flights and hotels on popular routes
- Implement hyper-localised marketing campaigns targeting global travellers
- Establish rigorous cost and performance monitoring from day one (LLM token usage, API call volumes)

### ROI Potential
- Deeper customer engagement
- New revenue streams (commissions on travel bookings)
- Enriched customer data for cross-selling FalconPay financial products
- Strengthened brand loyalty in global markets

---

## 2. Vision & Value Proposition

Zoop becomes the **intelligent travel companion** for FalconPay's customers.

### Key Capabilities
- **Conversational planning:** Users describe travel dreams in natural language; AI extracts intent, parameters (destination, dates, budget, preferences), and refines in dialogue
- **Personalised recommendations:** Past trips, explicit preferences, real-time feedback → tailored flights, hotels, experiences
- **Seamless booking & payment:** All components bookable directly through Zoop; payments via FalconPay (multi-currency)
- **Dynamic adjustments:** Conversational itinerary modification (e.g., "Add an extra day in Paris")
- **Real-time alerts:** Proactive notifications on flight delays, weather disruptions, local events

### FalconPay Integration Benefits
- **Payment gateway:** All transactions processed through FalconPay — multi-currency support (USD, EUR, NGN, and others)
- **Trust & security:** Leverages FalconPay's existing PCI DSS compliance and secure hosted payment pages
- **Payment methods:** Supports wallet, bank transfer, card, and USSD via FalconPay
- **Future potential:** Travel gift cards, currency exchange, and travel insurance could be offered via FalconPay's VAS offerings

---

## 3. Core Use Cases & Features

| Use Case | Description |
|---|---|
| Conversational Itinerary Planning | User provides natural language request → AI generates multi-day itinerary |
| Personalised Travel Recommendations | Proactive suggestions based on profile, past trips, real-time availability |
| Real-Time Booking & Payment Assistance | User reviews itinerary → system executes bookings via APIs → FalconPay payment |
| Dynamic Trip Adjustments | User requests changes → AI assesses feasibility, suggests alternatives, updates itinerary |

---

## 4. System Architecture

### 4.1 Architecture Pattern
**Hybrid multi-agent architecture** — Centralised Orchestration Agent (COA) + six specialist agents.

### 4.2 Core Architectural Principles
- **Modularity:** Independent development, deployment, and scaling of each agent
- **Interoperability:** Open standards (Google AtoA, MCP, AG-UI)
- **Scalability:** Serverless-ready; agents deployable as separate functions
- **User-Interaction:** Real-time, stateful communication via AG-UI

### 4.3 LLM Selection Rationale

| Model | Strengths | Weaknesses | Price (per 1M tokens) | Use Case |
|---|---|---|---|---|
| Gemini 1.5 Flash | Large context (1M), good reasoning, tool calling | — | Input: $0.075–0.15 / Output: $0.30–0.60 | Synthesis, Experience, Real-time Alerts |
| Gemini 2.0 Flash | Very low latency, improved tool use | Newer model | Input: $0.10 / Output: $0.40 | Same as above |
| DeepSeek V3 | Very low cost, strong reasoning, open-source | Smaller context (64K) | Input: $0.27 / Output: $1.10 | Budget Agent, User Profile Agent |

**Recommendation:** Gemini 1.5 Flash for majority of tasks (large context invaluable for multi-turn conversations). DeepSeek V3 for cost-sensitive structured operations.

### 4.4 Communication Protocols

#### Agent-to-Agent (AtoA) — Google Protocol
- Agents publish "Agent Cards" (JSON) describing capabilities, endpoints, input/output schemas
- COA sends AtoA messages to specialist agents with task parameters
- Agents return results/status via AtoA
- Orchestration patterns: Sequential, parallel, conditional execution within Mastra workflows

#### Model Context Protocol (MCP)
- Standardises how agents access external data/tools
- Each specialist agent acts as MCP client; dedicated MCP servers wrap underlying APIs
- Benefits: decoupling, security (IAM integration), consistent access

#### Agent-User Interaction Protocol (AG-UI)
- Developed by CopilotKit — streams JSON events over HTTP from backend to frontend
- Events: text chunks, tool calls, state patches, lifecycle signals
- Mastra provides `@mastra/agui` package for AG-UI formatting → real-time UI updates

### 4.5 End-to-End Data Flow Example

1. User: *"Plan a 5-day luxury ski trip to Whistler for 2 adults in February, include premium ski passes and a fine-dining experience. Budget $7000."*
2. Frontend (CopilotKit) sends request via AG-UI to COA
3. COA (Gemini Pro) parses intent, extracts slots, consults User Profile Agent
4. COA's Mastra workflow decomposes task:
   - Delegate to Flight & Hotel Agent (luxury accommodation, flights)
   - Delegate to Experience Agent (ski passes, fine dining)
   - Delegate to Budget Agent (monitor total)
5. Specialist agents use MCP tools to query external APIs → structured results
6. COA aggregates responses, synthesises luxury package, streams incremental updates via AG-UI
7. User reviews, requests modifications ("hotel with a spa") → cycle repeats
8. Final confirmation triggers Booking & Confirmation Agent → FalconPay payment
9. Payment processed, confirmations stored, itinerary finalised

---

## 5. Detailed Agent Design

### 5.1 Centralised Orchestration Agent (COA)
- **Purpose:** Primary user interface, conversation manager, task decomposer, aggregator
- **LLM:** Gemini 1.5 Pro (complex reasoning, planning, synthesis)
- **Mastra Components:** Graph-based workflows, memory (session state), AtoA tool calling

**Core Workflow Stages:**
1. Request ingestion & intent recognition
2. Task decomposition & specialist agent selection
3. Delegation (AtoA) with optional parallel execution
4. Response aggregation & synthesis
5. Error handling & retry logic
6. State management (Mastra memory)

### 5.2 Specialist Agents

#### Flight Agent
- **Responsibilities:** Search flights, compare prices, filter by preferences, manage bookings
- **LLM:** Gemini 1.5 Flash
- **Tools:** MCP clients to Skyscanner / Amadeus APIs
- **Input:** destination, dates, passengers, budget, preferences (airline, stops)
- **Output:** Structured list of flight options with prices, schedules, booking links

#### Hotel Agent
- **Responsibilities:** Search accommodations (hotels, vacation rentals), filter by amenities, price, reviews, location
- **LLM:** Gemini 1.5 Flash
- **Tools:** MCP clients to Booking.com / Expedia EPS Rapid / Hotelbeds
- **Input:** Location, dates, guest count, room preferences, budget
- **Output:** Structured hotel options with details, prices, availability

#### Experience Agent
- **Responsibilities:** Recommend tours, activities, restaurants, events — tailored to user interests
- **LLM:** Gemini 1.5 Flash
- **Tools:** MCP clients to Viator / GetYourGuide / Tiqets; RAG over local knowledge base
- **Input:** Location, dates, interests, budget
- **Output:** Curated list of experiences with descriptions, prices, booking info

#### Budget Management Agent
- **Responsibilities:** Track estimated vs. actual expenses, currency conversion, cost-saving suggestions
- **LLM:** DeepSeek V3 (cost-effective for numerical data)
- **Tools:** MCP client to currency exchange API; local cost-of-living dataset (RAG)
- **Input:** Budget limits, expense items
- **Output:** Budget status, alerts, alternative suggestions

#### User Profile & Preferences Agent
- **Responsibilities:** Store and retrieve user preferences (explicit and implicit), manage profile data
- **LLM:** DeepSeek V3 (structured data management)
- **Tools:** MCP client to user database (PostgreSQL)
- **Input:** userID, context
- **Output:** Preference data for personalisation

#### Real-time Travel Alert Agent
- **Responsibilities:** Monitor flight status, weather, travel advisories; notify user of relevant changes
- **LLM:** Gemini 1.5 Flash (fast summarisation)
- **Tools:** MCP clients to flight status APIs, weather services, news feeds
- **Input:** Trip itinerary (flights, locations, dates)
- **Output:** Alerts with severity, impact assessment, suggested actions

#### Booking & Confirmation Agent
- **Responsibilities:** Execute bookings, handle payment, send confirmations
- **LLM:** Gemini 1.5 Flash (structured interaction)
- **Tools:** MCP clients to GDS / hotel booking engines, FalconPay gateway, email service
- **Input:** Booking items, traveller details, payment token
- **Output:** Booking status, confirmation numbers, failure reasons

### 5.3 Human-in-the-Loop (HITL) Workflow
Uses Mastra's `suspend()`/`resume()` pattern:
- After generating suggestions, workflow **pauses** and stores state
- Waits for user to confirm choices via frontend
- When user clicks "Finalise", a request **resumes** the workflow with selected data

---

## 6. External API Integration Strategy

### 6.1 Flight Data Providers

| Provider | Key Features | Pricing Model |
|---|---|---|
| Skyscanner | Global content (1200+ partners), real-time & indicative prices, emissions data | Free for developers, commission-based commercial |
| Amadeus | GDS, advanced search, multi-city, calendar view | Free tiers + per-call (e.g., Flight Offers €0.025/req) |

**Recommendation:** Start with Skyscanner; add Amadeus for advanced features later.

### 6.2 Hotel & Accommodation Providers

| Provider | Key Features | Pricing Model |
|---|---|---|
| Booking.com | Vast inventory, real-time availability, Charges API | Free for partners, commission-share (25–40%) |
| Expedia EPS Rapid | 700K+ properties, rich content, flexible pricing | Custom terms |
| Hotelbeds | Global B2B inventory, real-time pricing, instant confirmation | Evaluation plan free, commercial upon sign-up |

**Recommendation:** Booking.com for straightforward commission model; EPS Rapid for richer content.

### 6.3 Tours & Activities Providers

| Provider | Key Features | Pricing Model |
|---|---|---|
| Viator | 300K+ experiences, real-time availability | Commission-based |
| GetYourGuide | Automatic availability/pricing updates | Commission-based |
| Tiqets | Museum & attraction tickets, RESTful API | Free for distributors, commission for suppliers |

**Recommendation:** Viator + GetYourGuide for global inventory; Tiqets for direct ticketing.

### 6.4 Mapping, Routing & Places

| Provider | Services | Free Tier | Commercial Use |
|---|---|---|---|
| Google Maps Platform | Maps, Routes, Places, Geocoding | $200 monthly credit | Yes |
| OpenRouteService | Routing, isochrones, POI | Very generous (500–7000 daily req) | Yes |
| Geoapify | Places, Geocoding, Routing | 3,000 credits/day | Yes (limited) |

**Recommendation:** OpenRouteService for routing + Geoapify for POI/hotel search. Google Maps for enhanced visualisation later.

### 6.5 FalconPay Payment Integration

**Principle:** All travel transactions use FalconPay's payment gateway.

**Flow:**
1. User confirms booking → backend calculates total in multi-currency
2. Backend initiates payment request to FalconPay API
3. FalconPay handles secure payment (wallet, bank transfer, card, USSD)
4. Webhook notifies backend of success/failure
5. On success → Booking Agent confirms with providers → user receives confirmation

**Security:**
- Never store raw payment credentials
- HTTPS + secure API key management
- PCI DSS compliance via FalconPay's hosted payment pages

---

## 7. Implementation Guide

### 7.1 Project Scaffolding
```bash
npx create-next-app@latest ai-trip-planner
# Select: TypeScript, ESLint, Tailwind CSS, App Router (yes), no src/
cd ai-trip-planner
```

### 7.2 Install Dependencies
```bash
npm install @mastra/core @ai-sdk/google ai @copilotkit/react-core @copilotkit/react-ui leaflet react-leaflet
npm install -D @types/leaflet
```

### 7.3 Integrate Mastra
```bash
npx mastra@latest init
# When asked for location, enter "."
```

Update `package.json` scripts:
```json
"scripts": {
  "dev": "next dev",
  "dev:mastra": "mastra dev",
  "build": "next build",
  "start": "next start"
}
```

### 7.4 Define the Trip Planner Agent
`mastra/agents/tripPlannerAgent.ts`
```typescript
import { google } from '@ai-sdk/google';
import { Agent } from '@mastra/core';
import { routePlannerTool } from '../tools/routePlannerTool';
import { placesSearchTool } from '../tools/placesSearchTool';
import { costEstimatorTool } from '../tools/costEstimatorTool';

export const tripPlannerAgent = new Agent({
  name: 'Trip Planner Agent',
  model: google('models/gemini-1.5-flash-latest'),
  tools: { routePlannerTool, placesSearchTool, costEstimatorTool },
  instructions: `
    You are a world-class AI travel agent...
  `,
});
```

### 7.5 Tools

#### routePlannerTool (OpenRouteService)
`mastra/tools/routePlannerTool.ts`
```typescript
import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import { getRoute } from '@/lib/openRouteServiceClient';

export const routePlannerTool = createTool({
  id: 'route-planner',
  inputSchema: z.object({ points: z.array(z.object({ lat: z.number(), lon: z.number() })).min(2) }),
  outputSchema: z.object({ polyline: z.array(z.array(z.number())), distance: z.number(), duration: z.number() }),
  execute: async ({ context }) => getRoute(context.points),
});
```

#### placesSearchTool (Geoapify)
`mastra/tools/placesSearchTool.ts`
```typescript
import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import { findPlaces } from '@/lib/geoapifyClient';

export const placesSearchTool = createTool({
  id: 'places-search',
  inputSchema: z.object({
    center: z.object({ lat: z.number(), lon: z.number() }),
    categories: z.array(z.string()),
    limit: z.number().optional().default(5),
  }),
  outputSchema: z.object({ places: z.array(z.any()) }),
  execute: async ({ context }) => ({ places: await findPlaces(context.center, context.categories, context.limit) }),
});
```

#### costEstimatorTool (RAG)
`mastra/tools/costEstimatorTool.ts`
```typescript
import { createTool } from '@mastra/core/tools';
import { z } from 'zod';
import { getCostDataForCity } from '@/lib/costOfLivingData';

export const costEstimatorTool = createTool({
  id: 'cost-estimator',
  inputSchema: z.object({ city: z.string(), budgetLevel: z.enum(['budget','mid-range','luxury']).default('mid-range') }),
  outputSchema: z.object({ costSummary: z.string() }),
  execute: async ({ context }) => {
    const data = await getCostDataForCity(context.city, context.budgetLevel);
    return { costSummary: `Cost data for ${context.city}...` };
  },
});
```

### 7.6 API Route for Chat
`app/api/chat/route.ts`
```typescript
import { mastra } from '@/mastra';
import { streamText } from 'ai';

export async function POST(req: Request) {
  const { messages } = await req.json();
  const workflow = mastra.getWorkflow('trip-planning-workflow');
  const result = await workflow.execute({ triggerData: { prompt: messages.at(-1).content } });
  return streamText(result.text);
}
```

### 7.7 Environment Variables (`.env.local`)
```
GEMINI_API_KEY=...
OPENROUTESERVICE_API_KEY=...
GEOAPIFY_API_KEY=...
FALCONPAY_API_KEY=...
```

---

## 8. Phased Development Plan

| Phase | Duration | Key Deliverables |
|---|---|---|
| Phase 1: MVP | 4–6 months | Conversational UI, flight & hotel search (Skyscanner, Booking.com), simple itinerary generation, FalconPay payment integration, user accounts |
| Phase 2: Enhanced Features | +3–5 months | Experience Agent, basic personalisation (RAG), map visualisation, HITL workflows, secondary API providers |
| Phase 3: Advanced AI & Scale | Ongoing | Proactive recommendations, multi-modal inputs (voice, images), deeper FalconPay integration (travel loans, insurance), A/B testing, group travel |

---

## 9. Cost Analysis

### 9.1 MVP Development Costs

| Category | Estimated Cost (USD) |
|---|---|
| AI/Agent Development (Mastra, LLM integration) | $25,000 – $50,000 |
| Frontend Development (Next.js, CopilotKit) | $20,000 – $35,000 |
| Backend Development (APIs, DB, FalconPay) | $20,000 – $40,000 |
| UI/UX Design | $7,000 – $15,000 |
| Third-Party API Integration | $5,000 – $12,000 |
| Testing & QA | $7,000 – $15,000 |
| Project Management | $10,000 – $20,000 |
| **Total MVP** | **$94,000 – $187,000** |

### 9.2 Monthly Operational Costs

| Item | Cost Range |
|---|---|
| LLM API (Gemini Flash, 1,000 active sessions) | ~$3.66 per 1k sessions |
| Third-party API overage | $0 – $500+ |
| Hosting (Vercel, cloud servers, database) | $100 – $500+ |
| Maintenance (developer time) | $2,000 – $6,000+ |
| Marketing | Variable |

**LLM cost example (1,000 sessions):**
- Avg 15,000 tokens/session → 15M tokens total
- 25% input, 75% output
- Gemini 1.5 Flash: input $0.075/M, output $0.30/M → ~$3.66 total

### 9.3 API Cost Optimisation Strategies
- Use commission-based APIs where possible (Skyscanner, Booking.com, Viator)
- Cache responses for static data (hotel descriptions, attraction details) per TOS
- Monitor token usage; optimise prompts and system instructions

---

## 10. Marketing & Go-to-Market Strategy

### 10.1 Target Audience Segments
- Tech-savvy millennials & Gen Z
- Business travellers
- Leisure travellers (domestic & international)
- Existing FalconPay users

### 10.2 Digital Marketing Channels
- **Social Media:** Instagram (visual destinations), TikTok (viral travel content), Facebook (communities), X (real-time engagement)
- **Influencer Marketing:** Partner with travel influencers for authentic reviews
- **SEO/SEM:** Keywords: "AI trip planner", "book international flights online", "affordable hotels worldwide", "multi-destination trip planner", "AI travel itinerary builder"
- **Content Marketing:** Blog posts on travel tips, destination guides, using the AI planner
- **Email Marketing:** Leverage FalconPay's existing email list for announcements and personalised offers

### 10.3 Partnerships
- Local travel agencies (co-branded solutions)
- Tourism development corporations (promote domestic tourism)
- Airlines and hotels (co-marketing, loyalty integrations)

### 10.4 Leveraging FalconPay's User Base
- In-app promotions within FalconPay app
- Targeted email/push campaigns
- Loyalty rewards (cashback on bookings via FalconPay)

### 10.5 Unique Selling Proposition (USP)
- **Trusted payment partner:** Seamless multi-currency transactions via FalconPay
- **Hyper-localised:** Understanding of regional destinations, visa info for popular routes
- **AI-powered personalisation:** Saves time and effort

---

## 11. Deployment & Operational Considerations

### 11.1 Deploying Mastra Agents
- **Direct Integration:** Agents live inside Next.js app, deployable as a single unit to Vercel
- **Environment Variables:** Store all secrets in Vercel project settings
- **Build & Deploy:** Automatic on push to main branch

### 11.2 Observability & Evals
- Mastra provides built-in logging and tracing → integrate with DataDog, Sentry
- Use Mastra Evals (model-graded, rule-based) to monitor agent performance (relevance, accuracy, bias)

### 11.3 Scalability
- Serverless functions auto-scale; monitor cold starts
- Implement rate limiting and backoff for external APIs
- Cache frequent queries where permissible

---

## 12. Security & Privacy

- **PII Handling:** Encrypt user profiles at rest and in transit; anonymise data for analytics; obtain explicit consent
- **Secure API Integration:** HTTPS; manage secrets via environment variables and vaults
- **Payment Security:** PCI DSS compliance; never store raw payment data; use FalconPay's secure hosted pages
- **LLM Safety:** Input sanitisation, output moderation to prevent prompt injection and harmful content
- **Data Governance:** Clear retention policies; role-based access control; regular audits

---

## 13. Key Metrics & Optimisation

| Metric | Description |
|---|---|
| Itinerary Planning Success Rate | % of queries resulting in an itinerary user engages with |
| Task Completion Rate by AI | % of delegated tasks successfully completed |
| Booking Conversion Rate | % of presented options that are booked |
| User Engagement with Recommendations | CTR, time spent viewing |
| Average Planning Time | Time from query to saved/booked itinerary |
| LLM Token Usage per Session | Monitor to optimise prompts |
| API Call Volume & Error Rates | Manage costs, identify integration issues |
| User Satisfaction (CSAT/NPS) | In-app surveys |

---

## 14. Future Enhancements

### Key Architectural Strengths
- Modularity, interoperability, scalability
- State-of-the-art AI (Gemini, DeepSeek) with cost-effective choices
- Rich user experience via CopilotKit and AG-UI
- Durable workflows with Human-in-the-Loop

### Planned Future Enhancements
- **New specialist agents:** Visa requirements, travel insurance, sustainability, accessibility
- **Proactive agent behaviour:** Unsolicited suggestions based on user patterns
- **Enhanced multimodality:** Voice commands, image-based destination search
- **Self-improving agents:** Reinforcement learning from user feedback
- **Cross-platform integration:** Slack, WhatsApp notifications
- **Ethical AI:** Transparency, user control, bias mitigation

---

*This document serves as the master context and blueprint for the Zoop platform. All implementation decisions should be referenced against this plan.*
