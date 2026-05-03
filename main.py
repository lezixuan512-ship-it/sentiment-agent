"""程序入口：加载环境变量，启动多Agent舆情监控流水线"""
import asyncio
import os
from dotenv import load_dotenv
from orchestrator import Orchestrator

async def main():
    load_dotenv()
    brand_knowledge = """
    我们是出海SaaS公司，产品是项目管理工具。
    运营稳定，无资金问题，最新版v2.5.1已修复崩溃问题。
    客服邮箱 support@example.com
    """
    orchestrator = Orchestrator(keywords=["BrandName", "项目管理工具"], brand_knowledge=brand_knowledge)
    print("===== 多Agent舆情监控系统启动 =====")
    results = await orchestrator.pipeline()
    print("\n===== 汇总（可推送飞书）=====")
    for r in results:
        if r["approved"]:
            print(f"【{r['intent']}】{r['post']} → {r['final_reply']}")

if __name__ == "__main__":
    asyncio.run(main())
