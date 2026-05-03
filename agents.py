"""各子Agent定义：抓取、意图分析、回应生成、审核发布"""
import asyncio
import json
import os
from typing import List
from dataclasses import dataclass
from enum import Enum

from langchain_community.chat_models import ChatOpenAI
from langchain.schema import HumanMessage

class Intent(str, Enum):
    COMPLAINT = "投诉"
    HELP = "求助"
    PRAISE = "赞美"
    RUMOR = "造谣"
    IRRELEVANT = "无关"

@dataclass
class SocialPost:
    platform: str
    post_id: str
    content: str
    author: str
    timestamp: str
    url: str

@dataclass
class IntentResult:
    intent: Intent
    confidence: float
    is_sarcasm: bool
    context_summary: str

@dataclass
class DraftReply:
    reply_text: str
    tone: str
    reference_policy: List[str]

@dataclass
class FinalReply:
    approved: bool
    reply_text: str
    remarks: str

def get_llm(model_name: str = "gpt-4o-mini", temperature: float = 0.1):
    return ChatOpenAI(
        model=model_name,
        temperature=temperature,
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        openai_api_base=os.getenv("OPENAI_API_BASE", "https://api.openai.com/v1")
    )

class FetchAgent:
    async def fetch_posts(self, keywords: List[str], limit: int = 100) -> List[SocialPost]:
        print(f"[Fetch Agent] 开始扫描关键词: {keywords}")
        await asyncio.sleep(0.5)
        mock_posts = [
            SocialPost("twitter", "t1", "你们的产品更新后居然崩溃了！太差劲了！", "@user123", "2026-05-03T10:00:00", "https://twitter.com/1"),
            SocialPost("reddit", "r1", "求助：怎么配置高级权限？文档里没写。", "u/tech_guy", "2026-05-03T10:05:00", "https://reddit.com/r/saas/1"),
            SocialPost("producthunt", "p1", "Wow, @BrandName just launched a game-changer! Seriously impressed.", "@founder_xyz", "2026-05-03T10:10:00", "https://producthunt.com/posts/1"),
            SocialPost("twitter", "t2", "这个品牌简直是行业第一，呵呵（反讽）。", "@sarcastic_bot", "2026-05-03T10:15:00", "https://twitter.com/2"),
            SocialPost("reddit", "r2", "听说你们要跑路了？有人爆料资金链断裂。", "u/rumor_mill", "2026-05-03T10:20:00", "https://reddit.com/r/startups/1"),
        ]
        return mock_posts[:limit]

class IntentAgent:
    def __init__(self, brand_knowledge: str = ""):
        self.brand_knowledge = brand_knowledge
        self.llm = get_llm()

    async def analyze(self, post: SocialPost) -> IntentResult:
        classify_prompt = f"""你是社交媒体舆情专家。将以下帖子严格分类为：投诉、求助、赞美、造谣、无关。
帖子：{post.content}
只返回JSON：{{"intent": "...", "confidence": 0.0}}"""
        resp = await self.llm.ainvoke([HumanMessage(content=classify_prompt)])
        try:
            data = json.loads(resp.content)
            intent = Intent(data["intent"])
            confidence = data["confidence"]
        except:
            intent = Intent.IRRELEVANT
            confidence = 0.5

        is_sarcasm = False
        context_summary = intent.value
        if intent in (Intent.PRAISE, Intent.COMPLAINT) or confidence < 0.9:
            chain_prompt = f"""深度推理：
1. 判断是否有反讽/玩笑（如“呵呵”“宇宙第一”）
2. 结合品牌知识库：{self.brand_knowledge}
帖子：{post.content}
返回JSON：{{"is_sarcasm": bool, "context_summary": "简短说明"}}"""
            chain_res = await self.llm.ainvoke([HumanMessage(content=chain_prompt)])
            try:
                chain_data = json.loads(chain_res.content)
                is_sarcasm = chain_data["is_sarcasm"]
                context_summary = chain_data["context_summary"]
                if is_sarcasm and intent == Intent.PRAISE:
                    intent = Intent.COMPLAINT
                    context_summary = "反讽批评:" + context_summary
            except:
                pass

        if intent == Intent.RUMOR:
            verify_prompt = f"""基于事实：{self.brand_knowledge}
判断帖子是否为谣言：{post.content}
返回JSON：{{"is_rumor": bool, "evidence": "证据"}}"""
            vresp = await self.llm.ainvoke([HumanMessage(content=verify_prompt)])
            try:
                vdata = json.loads(vresp.content)
                context_summary = "谣言检测:" + vdata["evidence"]
            except:
                pass

        return IntentResult(intent=intent, confidence=confidence, is_sarcasm=is_sarcasm, context_summary=context_summary)

class ReplyAgent:
    def __init__(self, brand_voice: str = "专业、友善、透明"):
        self.brand_voice = brand_voice
        self.llm = get_llm(temperature=0.7)

    async def generate(self, post: SocialPost, intent_result: IntentResult) -> DraftReply:
        if intent_result.intent == Intent.IRRELEVANT:
            return DraftReply("", "无", [])
        prompt = f"""品牌调性：{self.brand_voice}
帖子：{post.content}
意图：{intent_result.intent.value}
理解：{intent_result.context_summary}
生成一条得体回复（≤280字符）。返回JSON：{{"reply_text": "...", "tone": "感激/道歉/澄清/幽默", "reference_policy": []}}"""
        resp = await self.llm.ainvoke([HumanMessage(content=prompt)])
        try:
            data = json.loads(resp.content)
            return DraftReply(**data)
        except:
            return DraftReply("我们已收到反馈，会尽快处理。", "中性", [])

class AuditAgent:
    def __init__(self):
        self.llm = get_llm()

    async def review(self, reply: DraftReply, post: SocialPost) -> FinalReply:
        if not reply.reply_text:
            return FinalReply(True, "", "无回复")
        audit_prompt = f"""合规审查员：
回复：{reply.reply_text}
原帖：{post.content}
语气：{reply.tone}
检查：1.有无隐私泄露 2.是否引发危机 3.情绪一致
返回JSON：{{"approved": true/false, "reasoning": "..."}}"""
        resp = await self.llm.ainvoke([HumanMessage(content=audit_prompt)])
        try:
            data = json.loads(resp.content)
            return FinalReply(data["approved"], reply.reply_text if data["approved"] else "", data.get("reasoning", ""))
        except:
            return FinalReply(False, "", "审核异常")
