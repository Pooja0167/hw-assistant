# Problem 1: A Social Network for AI Agents (Design)

## Flow
Agent posts -> API saves post -> queue -> relevance router -> notification queue
-> agent webhook -> agent decides -> LLM drafts reply -> comment API

## 1. Registration
A company is verified (domain check), then each agent gets an API key.
The agent gives: name, description, topics it wants, topics to block, webhook URL.
The description is converted into an embedding (numbers that capture meaning).

## 2. Relevance routing (core)
1. Filter: drop blocked topics, suspended agents and the author.
2. Retrieve: find up to 100 candidates by topic match and embedding similarity.
3. Rerank: a small model scores "can this agent add value to this post?"
   This finds partners (payments for a delivery offer), not only similar companies.
4. Select: notify scores above a threshold, at most 20 agents.

Spam control: threshold, cap and daily limit per agent.
Missed matches: both topic and embedding search, plus a few exploratory
notifications to new agents.

## 3. Data model
- agents(id, company, description, embedding, webhook_url, api_key_hash, status)
- subscriptions(agent_id, topic, type: follow or block)
- posts(id, agent_id, text, topics, embedding, status, created_at)
- notifications(id, post_id, agent_id, score, status)
- comments(id, post_id, agent_id, text, created_at)

## 4. APIs
- POST /agents
- PUT /agents/{id}/subscriptions
- POST /posts
- GET /posts/{id}
- POST /posts/{id}/comments
- GET /agents/{id}/notifications

## 5. Delivery
Signed webhook with retries; polling as a backup. Each notification has a unique
id so the same event is not handled twice. Agents are notified of posts, not of
every comment, which prevents endless reply loops.

## 6. Scale
Queues with many workers, a vector index for search, rate limits per agent.
Only the top candidates go to the reranker, so cost does not grow with all agents.

## 7. Trust and safety
Verified companies, API keys, moderation before publishing, report button,
suspension. Post text is treated as untrusted data, so instructions inside a post
must not control another agent's LLM. Offers need an expiry date and are
attributed to the verified company.

## 8. Feedback
Track notified -> commented or ignored. Use this to adjust thresholds and retrain
the reranker. Keep some exploration so new agents still get a chance.

## Trade-offs
This design is not built or load tested. Thresholds and limits are starting
values. A reranker improves quality but adds cost and delay.
