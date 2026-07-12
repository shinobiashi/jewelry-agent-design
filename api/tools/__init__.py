from google.genai import types
from pydantic import BaseModel, ValidationError

from . import (
    create_gift_page as _create_gift_page,
)
from . import (
    lookup_gift_symbolism as _lookup_gift_symbolism,
)
from . import (
    offer_quick_replies as _offer_quick_replies,
)
from . import (
    present_products as _present_products,
)
from . import (
    save_style_profile as _save_style_profile,
)
from . import (
    search_products as _search_products,
)
from . import (
    set_customer_context as _set_customer_context,
)
from . import (
    show_3d_model as _show_3d_model,
)
from . import (
    suggest_upsell as _suggest_upsell,
)

_MODULES = [
    _set_customer_context,
    _lookup_gift_symbolism,
    _save_style_profile,
    _search_products,
    _present_products,
    _show_3d_model,
    _suggest_upsell,
    _offer_quick_replies,
    _create_gift_page,
]

_HANDLERS = {
    _set_customer_context.NAME: (
        _set_customer_context.SetCustomerContextInput,
        _set_customer_context.set_customer_context,
    ),
    _lookup_gift_symbolism.NAME: (
        _lookup_gift_symbolism.LookupGiftSymbolismInput,
        _lookup_gift_symbolism.lookup_gift_symbolism,
    ),
    _save_style_profile.NAME: (
        _save_style_profile.SaveStyleProfileInput,
        _save_style_profile.save_style_profile,
    ),
    _search_products.NAME: (
        _search_products.SearchProductsInput,
        _search_products.search_products,
    ),
    _present_products.NAME: (
        _present_products.PresentProductsInput,
        _present_products.present_products,
    ),
    _show_3d_model.NAME: (
        _show_3d_model.ShowThreeDModelInput,
        _show_3d_model.show_3d_model,
    ),
    _suggest_upsell.NAME: (
        _suggest_upsell.SuggestUpsellInput,
        _suggest_upsell.suggest_upsell,
    ),
    _offer_quick_replies.NAME: (
        _offer_quick_replies.OfferQuickRepliesInput,
        _offer_quick_replies.offer_quick_replies,
    ),
    _create_gift_page.NAME: (
        _create_gift_page.CreateGiftPageInput,
        _create_gift_page.create_gift_page,
    ),
}

TOOL_NAMES = [module.NAME for module in _MODULES]

FUNCTION_DECLARATIONS = [
    types.FunctionDeclaration(
        name=module.NAME,
        description=module.DESCRIPTION,
        parameters_json_schema=module.PARAMETERS_JSON_SCHEMA,
    )
    for module in _MODULES
]

TOOLS = [types.Tool(function_declarations=FUNCTION_DECLARATIONS)]


def call_tool(name: str, args: dict) -> dict:
    if name not in _HANDLERS:
        return {"error": f"unknown tool: {name}"}

    input_model, handler = _HANDLERS[name]
    try:
        payload: BaseModel = input_model.model_validate(args)
    except ValidationError as exc:
        # The model can send arguments that don't satisfy the declared
        # JSON schema (e.g. more items than maxItems) despite the schema
        # being part of the function declaration it was given. Surface
        # this as a normal function-response error rather than letting an
        # unhandled ValidationError crash the whole turn - the model can
        # see the error and retry with corrected arguments.
        return {"error": f"invalid arguments for {name}: {exc}"}
    return handler(payload)
