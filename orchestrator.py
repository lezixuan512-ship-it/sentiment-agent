"""多Agent协调器：串联 Fetch → Intent → Reply → Audit"""
import asyncio
from typing import List, Dict
from agents import (FetchAgent, IntentAgent, ReplyAgent, AuditAgent, SocialPost, Intent, DraftReply)

class Orchestrator:
    def __init__(self, keywords: List[str], brand_knowledge: str):
        self.fetch_agent = FetchAgent()
        self.intent_agent = IntentAgent(brand_knowledge)
        self.reply_agent = ReplyAgent()
        self.audit_agent = AuditAgent()
        self.keywords = keywords

    async def pipeline(self) -> List[Dict]:
        posts = await self.fetch_agent.fetch_posts(self.keywords)
        intent_results = await asyncio.gather(*[self.intent_agent.analyze(p) for p in posts])

        reply_tasks = []
        for post, intent in zip(posts, intent_results):
            if intent.intent != Intent.IRRELEVANT:
                reply_tasks.append(self.reply_agent.generate(post, intent))
            else:
                reply_tasks.append(asyncio.sleep(0, result=DraftReply("", "", [])))
        reply_results = await asyncio.gather(*reply_tasks)

        audit_results = await asyncio.gather(*[self.audit_agent.review(reply, post) for reply, post in zip(reply_results, posts)])

        results = []
        for post, intent, reply, audit in zip(posts, intent_results, reply_results, audit_results):
            record = {
                "post": post.content, "platform": post.platform, "intent": intent.intent.value,
                "sarcasm": intent.is_sarcasm, "context": intent.context_summary,
                "reply_draft": reply.reply_text, "approved": audit.approved,
                "final_reply": audit.reply_text, "remarks": audit.remarks
            }
            results.append(record)
            print(f"✓ [{post.platform}] {intent.intent.value} | 回复: {audit.reply_text[:50]}...")
        return results
