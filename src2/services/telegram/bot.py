import logging
from typing import Optional

from telegram import Update
from telegram.ext import Application, MessageHandler, CommandHandler, filters, ContextTypes

from src2.schemas.api.ask import AskResponse, AskRequest
from src2.schemas.api.search import HybridSearchRequest
from src2.services.ollama.prompts import RAGPromptBuilder

logger = logging.getLogger(__file__)


class TelegramBot:
    
    def __init__(
        self,
        bot_token: str,
        opensearch_client,
        ollama_client,
        embeddings_client,
        # langfuse_tracer,
        cache_client
    ):
        
        self.bott_token = bot_token
        self.opensearch_client = opensearch_client
        self.embeddings_client = embeddings_client
        self.ollama_client = ollama_client
        # self.langfuse_tracer = langfuse_tracer
        self.cache_client = cache_client
        
        
    async def start(self) -> None:
        
        logger.info(f"starting telegram bot")
        
        self.application = Application.builder().token(self.bott_token).build()
        
        self.application.add_handler(CommandHandler("start", self._start_command))
        self.application.add_handler(CommandHandler("help", self._help_command))
        self.application.add_handler(CommandHandler("search", self._search_command))
        self.application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self._handle_question))
        
        
        await self.application.initialize()
        await self.application.start()
        await self.application.updater.start_polling()
        
        logger.info(f"telegram bot started successfully")
        
        
    async def stop(self):
        
        if self.application:
            await self.application.updater.stop()
            await self.application.stop()
            await self.application.shutdown()
            
            logger.info(f"telegram bot stopped")
            
    
    async def _start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        
        await update.message.reply_text(
            "welcome to the arxive paper curator!\n\n"
            "ask your questions about `CS` and i will provide answers with their sources from arxiv.\n\n"
            "commands:\n"
            "/help - show help\n"
            "/search <keywords> - search papers"
        )
        
    async def _help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        
        await update.message.reply_text(
            "send me any question about `Computer Science`.\n\n"
            "Examples:\n"
            "   - what is a transformer?\n"
            "   - does text summarization need attention mechanism?\n"
            "   - explain deep learning\n"
            "use /search to find specific papers"
        )
        
    async def _search_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        
        if not context.args:
            await update.message.reply_text("Usage: /search <keywords>\nExample: /search transformers")
            return
        
        query = " ".join(context.args)
        await update.message.chat.send_action("typing")
        try:
            
            query_embedding = self.embeddings_client.embed_query(query)
            results = self.opensearch_client.search_unified(
                query=query,
                query_embedding=query_embedding,
                size=10,
                use_hybrid=True
            )
            hits = results.get("hits", [])
            if not hits:
                await update.message.reply_text("no papers found. please try another keyword")
                return
            
            seen_ids = set()
            unique_papers = []
            for hit in hits:
                arxiv_id = hit.get("arxiv_id", "")
                if arxiv_id and arxiv_id not in seen_ids:
                    seen_ids.add(arxiv_id)
                    unique_papers.append(hit)
                # if len(unique_papers) >=5:
                #     break
                
            response = f"found {len(unique_papers)} related papers:\n\n"
            for idx, hit in enumerate(unique_papers, 1):
                title = hit.get("title", "no title")
                arxiv_id = hit.get("arxiv_id", "")
                url = f"https://arxiv.org/abs/{arxiv_id}"
                response += f"{idx}. {title}\n{url}\n\n"
                
            await update.message.reply_text(response, disable_web_page_preview=True)
            
        except Exception as e:
            logger.error(f"telegram search failed: {str(e)}")
            await update.message.reply_text(f"telegram search failed: {str(e)}")
      
            
    async def _handle_question(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
        
        query = update.message.text
        await update.message.chat.send_action("typing")
        
        try:
            ask_request = AskRequest(
                query=query,
                top_k=5,
                use_hybrid=True,
                model="llama3.2:1b",
                categories=["cs.AI", "cs.LG"]
            )
            
            if self.cache_client:
                try:
                    cached_response = self.cache_client.find_cached_response(ask_request)
                    if cached_response:
                        await self._send_answer(update, cached_response)
                        return
                except Exception as e:
                    logger.error(f"checking cache failure: {str(e)}")
            
            
            query_embedding = None
            if ask_request.use_hybrid == True:
                try:
                    query_embedding = await self.embeddings_client.embed_query(query)
                    logger.info(f"query embedding created successfully")
                except Exception as e:
                    logger.warning(f"generating embedding for query failed: {str(e)}")
                    
            search_results = self.opensearch_client.search_unified(
                query=query,
                query_embedding=query,
                size=ask_request.top_k,
                use_hybrid=ask_request.use_hybrid if query_embedding is not None else False
            )
            
            chunks = []
            sources_set = set()
            
            for hit in search_results.get("hits", []):
                arxiv_id = hit.get("arxiv_id", "")
                chunk_text = hit.get("chunk_text", (hit.get("abstract")))
                chunks.append(
                    {
                        "arxiv_id": arxiv_id,
                        "chunk_text":chunk_text
                    }
                )
                
                if arxiv_id:
                    clean_arxiv_id = arxiv_id.split("v")[0] if "v" in arxiv_id else arxiv_id
                    sources_set.add(f"https://arxiv.org/pdf/{clean_arxiv_id}.pdf")

            sources = list(sources_set)
            
            if not chunks:
                await update.message.reply_text("no relevant papers found. please try another keyword")
                return
            
            prompt_builder = RAGPromptBuilder()
            prompt = prompt_builder.create_rag_prompt(
                query=query,
                chunks=chunks
            ) 
            
            ollama_response = await self.ollama_client.generate(model="llama3.2:1b", prompt=prompt, stream=False)
            answer = ollama_response.get("response", "") if ollama_response else ""
            
            response = AskResponse(
                query=query,
                answer=answer,
                sources=sources, 
                chunks_used=len(chunks),
                search_mode="hybrid"
            )
            
            if self.cache_client:
                try:
                    await self.cache_client.store_response(ask_request, response)
                except Exception as e:
                    pass
                
            await self._send_answer(update, response)
            
        except Exception as e:
            logger.error(f"question handling failure: {str(e)}", exc_info=True)
            await update.message.reply_text(f"error: {str(e)}")
            
            
    async def _send_answer(self, update: Update, response: AskResponse) -> None:
        
        message = f"**Answer:**\n{response.answer}\n"
        
        if response.sources:
            message += "\n**Sources:**\n"
            for idx, source_url in enumerate(response.sources[:5], 1):
                arxiv_id = source_url.split("/")[-1].replace(".pdf", "")
                message += f"{idx}. https://arxiv.org/abs/{arxiv_id}\n"
                
                
            try:
                await update.message.reply_text(message, parse_mode="Markdown", disable_web_page_preview=True)
                
            except Exception as e:
                await update.message.reply_text(message, disable_web_page_preview=True)