import logging
import json
from typing import Iterator
import httpx
import gradio as gr


logger = logging.getLogger(__name__)

API_BASE_URL = "http://localhost:8000/api/v1"
DEFAULT_MODEL = "llama3.2:1b"
DEFAULT_CATEGORIES = ["cs.AI", "cs.LG"]



async def stream_response(
    query: str,
    top_k: int = 3,
    use_hybrid: bool = True,
    model: str = DEFAULT_MODEL,
    categories: str = ""
    ) -> Iterator[str]:
    
    if not query.strip():
        yield "enter a query please!"
        return
    
    category_list = [category for category in categories.split(",") if category.strip()]
    
    data = {
        "query": query,
        "top_k": top_k,
        "use_hybrid": use_hybrid,
        "model": model,
        categories: category_list
    }
    
    try:
        async with httpx.AsyncClient(timeout=60.0) as client:
            async with client.stream("POST", url=f"{API_BASE_URL}/stream", json=data, headers={"Accept": "text/plain"}) as response:
                if response.status_code != 200:
                    yield f"error: API returned {response.status_code} code"
                    return
                
                current_answer = ""
                sources = []
                search_mode = ""
                chunks_used = 0
                
                async for line in response.aiter_lines():
                    if line.startswith("data: "):
                        data_str = line[6:]
                        try:
                            data = json.loads(data_str)
                            if "error" in data:
                                yield f"error: {data["error"]}"
                                return
                            
                            if "sources" in data:
                                sources = data["sources"]
                                chunks_used = data.get("chunks_used", 0)
                                search_mode = data.get("search_mode", "unknown")
                                continue
                            
                            if "chunk" in data:
                                current_answer += data["chunk"]
                                full_answer = current_answer
                                if sources or chunks_used:
                                    full_answer += f"\n\n**Search Info:**\n"
                                    full_answer += f"- Mode: {search_mode}\n"
                                    full_answer += f"- Chunks used: {chunks_used}\n"
                                    if sources:
                                        full_answer += f"- Sources: {len(sources)} papers\n"
                                        for i, source in enumerate(sources[:3], 1):  # Show first 3 sources
                                            full_answer += f"  {i}. [{source.split('/')[-1]}]({source})\n"
                                        if len(sources) > 3:
                                            full_answer += f"  ... and {len(sources) - 3} more\n"

                                yield full_answer
                                
                            if data.get("done", False):
                                final_answer = data.get("answer", current_answer)
                                if final_answer != current_answer:
                                    current_answer = final_answer


                                full_answer = current_answer
                                if sources or chunks_used:
                                    full_answer += f"\n\n**Search Info:**\n"
                                    full_answer += f"- Mode: {search_mode}\n"
                                    full_answer += f"- Chunks used: {chunks_used}\n"
                                    if sources:
                                        full_answer += f"- Sources: {len(sources)} papers\n"
                                        for i, source in enumerate(sources[:3], 1):
                                            full_answer += f"  {i}. [{source.split('/')[-1]}]({source})\n"
                                        if len(sources) > 3:
                                            full_answer += f"  ... and {len(sources) - 3} more\n"

                                yield full_answer
                                break

                        except json.JSONDecodeError:
                            continue  # Skip malformed JSON lines

    except httpx.RequestError as e:
        yield f"connection error: {str(e)}\nbe sure that the API server is running at {API_BASE_URL}"
    except Exception as e:
        yield f"unknown error: {str(e)}"
                                
                                    
    
    

def create_gradio_interface():
    
    with gr.Blocks(
        title="arxiv paper curator RAG agent",
        theme=gr.themes.Soft()
    ) as interface:
        
        gr.Markdown(
            """
            arxiv paper curator RAG agent
            
            ask your questions about AI and machine learning reasearch papers from arxiv.
            the system will answer your questions based on retrieved relevant arxiv papers.
            """
        )
        
        with gr.Row():
            with gr.Column(scale=3):
                query = gr.Textbox(
                    label="your question",
                    placeholder="enter your question here.."
                )
            with gr.Column(scale=1):
                submit_button = gr.Button("submit", variant="primary", size="md")
                
        with gr.Row():
            with gr.Column():
                with gr.Accordion("advanced options", open=False):
                    top_k = gr.Slider(
                        maximum=10,
                        minimum=1,
                        step=1,
                        value=3,
                        label="number of chunks to retrieve",
                        info="more chunks , more context, slower"
                    )
                    
                    use_hybrid = gr.Checkbox(
                        value=True,
                        label="enable hybrid search (bm25 + vector)",
                        info="better results than only bm25"
                    )
                    
                    model_choice = gr.Dropdown(
                        choices=[
                            "llama3.2:1b", 
                            "llama3.2:3b", 
                            "llama3.1:8b", 
                            "qwen2.5:7b"
                        ],
                        value=DEFAULT_MODEL,
                        info="the LLM to generate the answer based on retrieved chunks"
                    )
                    
                    categories = gr.Textbox(
                        label="arxiv categories - Optional",
                        placeholder="cs.AI, cs.LG, cs.CL",
                        info="Comma-separated. Leave empty for all categories"
                    )
                    
        response = gr.Markdown(
            label="Answer",
            value="ask a question",
            height=400,
            elem_classes=["response-markdown"]
        )
        
        gr.Examples(
            inputs=[query, top_k, use_hybrid, model_choice, categories],
            examples=[
                ["What are transformers in machine learning?", 3, True, "llama3.2:1b", "cs.AI, cs.LG"],
                ["How do convolutional neural networks work?", 5, True, "llama3.2:1b", "cs.CV, cs.LG"],
                ["What is attention mechanism in deep learning?", 4, False, "llama3.2:1b", "cs.AI"],
                ["Explain reinforcement learning algorithms", 3, True, "llama3.2:1b", "cs.LG, cs.AI"],
                ["What are the latest developments in NLP?", 5, True, "llama3.2:1b", "cs.CL"],
            ],
        )
        
        submit_button.click(
            fn=stream_response,
            inputs=[query, top_k, use_hybrid, model_choice, categories],
            outputs=[response],
            show_progress="minimal",
        )
        
        query.submit(
            fn=stream_response,
            inputs=[query, top_k, use_hybrid, model_choice, categories],
                        outputs=[response],
                        show_progress="minimal",
        )
        
        
    return interface
        
        
    
    
    
def main():
    
    print(f"starting arxiv paper curator.")
    print(f"Base url: {API_BASE_URL}")
    
    interface = create_gradio_interface()
    interface.launch(
        server_name="0.0.0.0",
        server_port=7861,
        share=False,
        show_error=True,
        quiet=False
    )
    
    


if __name__ == "__main__":
    main()