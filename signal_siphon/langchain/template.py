from __future__ import annotations

from typing import Any, Dict

try:
    from langchain_core.prompts import PromptTemplate
except ImportError:
    PromptTemplate = object  # Fallback if langchain isn't installed

from ..templating.jinja import JinjaHydrator
from ..adapters.base import SignalAdapter


class HydratedPromptTemplate(PromptTemplate):
    """
    A LangChain PromptTemplate that automatically statically analyzes its Jinja2 template,
    fetches required fields via SignalAdapters, and fully hydrates the context *before*
    passing the rendered string to the LLM.
    """

    ext_adapters: Dict[str, SignalAdapter] = {}
    _hydrator: JinjaHydrator = JinjaHydrator()

    def __init__(self, **kwargs):
        if "template_format" not in kwargs or kwargs["template_format"] != "jinja2":
            raise ValueError(
                "HydratedPromptTemplate currently only supports template_format='jinja2'"
            )
        super().__init__(**kwargs)

    async def aformat(self, **kwargs: Any) -> str:
        """
        Asynchronously format the prompt with the inputs.
        This intercepts the standard rendering process to inject the GraphQL/REST fetches.
        """
        return await self._hydrator.hydrate_context(
            self.template, self.ext_adapters, kwargs
        )

    def format(self, **kwargs: Any) -> str:
        """
        Synchronous formatting is heavily discouraged because it requires blocking
        the thread to execute async network calls. Currently throws an error guiding
        to `aformat()` or `.ainvoke()`.
        """
        raise NotImplementedError(
            "HydratedPromptTemplate performs network requests and must be called asynchronously. "
            "Please use `.aformat(...)` or LangChain's `.ainvoke(...)` instead."
        )
