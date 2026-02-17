# binding/controllers/chat_controller.py
"""
Handles:
  - GET  /           (health check)
  - POST /sakhi/chat (full chat flow: onboarding, guardrails, routing, response)
"""

import re
import asyncio

from fastapi import APIRouter, HTTPException

from binding.schemas.chat_schemas import ChatRequest
from modules.user_profile import (
    get_user_profile,
    get_user_by_phone,
    create_partial_user,
    update_user_profile,
)
from modules.response_builder import (
    classify_message,
    generate_medical_response,
    contains_telugu_unicode,
    is_mostly_english,
    force_rewrite_to_tinglish,
    force_rewrite_to_telugu,
)
from modules.conversation import save_user_message, save_sakhi_message, get_last_messages
from modules.model_gateway import get_model_gateway, Route
from modules.slm_client import get_slm_client
from modules.guardrails import get_guardrails
from modules.search_hierarchical import hierarchical_rag_query, format_hierarchical_context
from modules.lead_manager import handle_lead_flow, _get_chat_state
from modules.user_rewards import (
    award_points,
    store_new_question,
    get_user_rewards,
    classify_for_reward,
    RewardType,
)

router = APIRouter()

# Initialize singleton instances
model_gateway = get_model_gateway()
slm_client = get_slm_client()
guardrails = get_guardrails()


# ──────────────────────────────────────────────
# GET / (Health Check)
# ──────────────────────────────────────────────
@router.get("/")
def home():
    return {"message": "Sakhi API working!"}


# ──────────────────────────────────────────────
# POST /sakhi/chat
# ──────────────────────────────────────────────
@router.post("/sakhi/chat")
async def sakhi_chat(req: ChatRequest):
    # 1. Resolve or Create User
    user = None
    if req.user_id:
        user = get_user_profile(req.user_id)
    elif req.phone_number:
        user = get_user_by_phone(req.phone_number)

    # If new user (by phone), create them
    if not user:
        if req.phone_number:
            try:
                user = create_partial_user(req.phone_number)
                return {
                    "reply": "Welcome to Sakhi! I'm here to support you on your health journey. ❤️ \n Let's get started! What should I call you? (Please type just your name, e.g., Deepthi)",
                    "mode": "onboarding",
                    "intent": "The intent is to onboarding the user",
                }
            except Exception as e:
                raise HTTPException(
                    status_code=500, detail=f"Failed to register user: {e}"
                )
        else:
            raise HTTPException(
                status_code=400, detail="user_id or phone_number is required"
            )

    user_id = user.get("user_id")

    # ── 2. Onboarding Flow ──────────────────────
    onboarding_response = _handle_onboarding(user_id, user, req.message.strip())
    if onboarding_response:
        return onboarding_response

    msg = req.message.strip()

    # ── 3. Special Commands ─────────────────────
    if msg.lower() == "/rewards":
        total = get_user_rewards(user_id)
        return {
            "reply": f"🏆 You have earned {total} reward points! Keep asking questions to earn more.",
            "mode": "rewards",
            "intent": "The intent is to show rewards",
        }

    # ── 4. Lead Flow ────────────────────────────
    lead_response = _handle_lead_flow(user_id, msg, user)
    if lead_response:
        return lead_response

    # ── 5. Guardrails: Out-of-Scope Detection ───
    redirect_response = guardrails.get_redirect_for_out_of_scope(req.message)
    if redirect_response:
        try:
            save_user_message(user_id, req.message, req.language)
            save_sakhi_message(user_id, redirect_response, req.language)
        except Exception:
            pass
        return {
            "reply": redirect_response,
            "mode": "general",
            "language": req.language,
            "intent": "out_of_scope",
        }

    # Save user message
    try:
        save_user_message(user_id, req.message, req.language)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to save user message: {e}"
        )

    # ── 6. Parallel Processing ──────────────────
    from modules.translation_service import translate_query

    translation_task = asyncio.create_task(translate_query(req.message, target_lang="en"))
    classification_task = asyncio.create_task(classify_message(req.message))
    intent_task = asyncio.create_task(
        slm_client.generate_intent_label(req.message, language=req.language)
    )

    try:
        english_intent_query, classification, intent_label = await asyncio.gather(
            translation_task, classification_task, intent_task
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed during initial processing: {e}"
        )

    route = await model_gateway.decide_route(english_intent_query)

    # Decide final response language
    detected_lang = classification.get("language", "en").lower()
    if detected_lang == "tinglish":
        target_lang = "Tinglish"
    elif detected_lang in ["telugu", "te"]:
        target_lang = "Telugu"
    else:
        target_lang = "English"

    # Fetch user name for personalization
    user_name = _get_user_name(user_id)
    history = get_last_messages(user_id, limit=5)

    # ── 7. Route to appropriate handler ─────────
    if route == Route.SLM_DIRECT:
        return await _handle_slm_direct(
            req, user_id, target_lang, user_name, intent_label
        )
    elif route == Route.SLM_RAG:
        return await _handle_slm_rag(
            req, user_id, target_lang, user_name, english_intent_query, intent_label
        )
    else:
        return await _handle_openai_rag(
            req, user_id, target_lang, user_name, history, intent_label
        )


# ═══════════════════════════════════════════════
# PRIVATE HELPER FUNCTIONS
# ═══════════════════════════════════════════════


def _handle_onboarding(user_id: str, user: dict, msg: str):
    """Handle onboarding states (name → gender → location). Returns a response dict or None."""
    current_name = user.get("name")
    current_gender = user.get("gender")
    current_location = user.get("location") or user.get("Location")

    print(
        f"DEBUG: User={user_id}, Name={current_name}, Gender={current_gender}, Location={current_location}"
    )

    if not current_name:
        update_user_profile(user_id, {"name": msg})
        return {
            "reply": f"Nice to meet you, {msg}! Can you let me know your gender ? (Please reply with 'Male' or 'Female')",
            "mode": "onboarding",
            "intent": "The intent is to ask for gender",
        }

    elif not current_gender:
        update_user_profile(user_id, {"gender": msg})
        return {
            "reply": "Got it. And finally, what's your location (City/Town)? (e.g., Vizag)",
            "mode": "onboarding",
            "intent": "The intent is to ask for location",
        }

    elif not current_location:
        update_user_profile(user_id, {"location": msg})
        long_intro = (
            "Thank you! Your profile is all set.\n"
            "Welcome to JanmaSethu. I know that the journey to parenthood is filled with ups and downs, endless questions, and moments where you just need someone to listen.\n\n"
            "That is why I am here.\n\n"
            "I am Sakhi, and I want you to think of me not just as a tool, but as your trusted companion. I am your judgment-free friend, here to hold your hand through it all—from pre-parenthood to pregnancy and beyond.\n\n"
            "How can I help you today?\n\n"
            "💛 I am a Safe Space: Pour your heart out, ask me the \"silly\" questions, or just vent. I am here to listen without judgment.\n\n"
            "👩‍⚕️ I offer Doctor-Approved Trust: While I speak to you like a friend, my wisdom comes from validated medical professionals, so you can trust the guidance I give.\n\n"
            "🧠 I bring Visual Clarity: Confused by medical terms? I use simple infographics to make complex topics clear and easy to understand.\n\n"
            "My goal is to restore your faith and give you strength when you need it most. I am ready to listen whenever you are ready to talk.\n\n"
        )
        return {
            "reply": long_intro,
            "mode": "onboarding_complete",
            "image": "Sakhi_intro.png",
            "intent": "The intent is to complete the onboarding",
        }

    return None  # Onboarding complete, proceed to normal flow


def _handle_lead_flow(user_id: str, msg: str, user: dict):
    """Handle lead flow if active. Returns a response dict or None."""
    try:
        chat_state = _get_chat_state(user_id)
        if chat_state is None:
            chat_state = {}

        if msg.lower() == "/newlead" or (
            chat_state.get("lead_flow") and chat_state["lead_flow"].get("step")
        ):
            return handle_lead_flow(user_id, msg, user)
    except Exception as e:
        print(f"❌ ERROR in Lead Flow: {e}")
        if "sakhi_chat_states" in str(e):
            print(
                "⚠️ HINT: Did you run setup_leads_strict.sql? The 'sakhi_chat_states' table might be missing."
            )
    return None


def _get_user_name(user_id: str) -> str | None:
    """Fetch user name for personalization."""
    try:
        profile = get_user_profile(user_id)
        if profile:
            name = profile.get("name")
            if name and name.strip():
                return name
    except Exception as e:
        print(f"DEBUGGING ERROR: Failed to fetch profile for name: {e}")
    return None


def _clean_response(text: str) -> str:
    """Apply guardrails cleanup and nuclear cleanup to a response."""
    cleaned = guardrails.clean_output(text)
    cleaned = re.sub(r"(?i)\b(aam|aayi)\b[,.]*", "", cleaned).strip()
    return cleaned


async def _handle_slm_direct(req, user_id, target_lang, user_name, intent_label):
    """Route 1: SLM_DIRECT — Small talk, no RAG."""
    try:
        final_ans = await slm_client.generate_chat(
            message=req.message,
            language=target_lang,
            user_name=user_name,
        )

        if target_lang.lower() == "tinglish":
            if contains_telugu_unicode(final_ans) or is_mostly_english(final_ans):
                print("⚠️ SLM Validation Failure. Forcing Rewrite.")
                final_ans = await force_rewrite_to_tinglish(
                    final_ans, user_name=user_name
                )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to generate SLM chat response: {e}"
        )

    try:
        save_sakhi_message(user_id, final_ans, target_lang)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to save Sakhi message: {e}"
        )

    final_ans = _clean_response(final_ans)
    # Strip follow-up questions for small talk
    final_ans = re.sub(
        r"(?i)\n\s*follow\s*-?\s*ups?\s*:.*$", "", final_ans, flags=re.DOTALL
    ).strip()

    asyncio.create_task(award_points(user_id, RewardType.CONVERSATIONAL))

    return {
        "reply": final_ans,
        "mode": "general",
        "language": target_lang,
        "route": "slm_direct",
        "intent": intent_label,
    }


async def _handle_slm_rag(
    req, user_id, target_lang, user_name, english_intent_query, intent_label
):
    """Route 2: SLM_RAG — Simple medical, RAG + SLM."""
    try:
        search_query = english_intent_query if english_intent_query else req.message
        kb_results, rag_best_similarity = await hierarchical_rag_query(search_query)
        context_text = format_hierarchical_context(kb_results)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to perform RAG search: {e}"
        )

    try:
        effective_lang = (
            "English" if target_lang in ["Tinglish", "Telugu"] else target_lang
        )

        final_ans = await slm_client.generate_rag_response(
            context=context_text,
            message=req.message,
            language=effective_lang,
            user_name=user_name,
        )

        if target_lang == "Tinglish":
            print("ℹ️  Tinglish requested. Converting English SLM response to Tinglish...")
            final_ans = await force_rewrite_to_tinglish(final_ans, user_name=user_name)
        elif target_lang == "Telugu":
            print("ℹ️  Telugu requested. Converting English SLM response to Telugu...")
            final_ans = await force_rewrite_to_telugu(final_ans, user_name=user_name)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to generate SLM RAG response: {e}"
        )

    try:
        save_sakhi_message(user_id, final_ans, target_lang)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to save Sakhi message: {e}"
        )

    # Extract media metadata
    infographic_url, youtube_link = _extract_media_metadata(kb_results)

    response_payload = {
        "reply": _clean_response(final_ans),
        "mode": "medical",
        "language": target_lang,
        "youtube_link": youtube_link,
        "infographic_url": infographic_url,
        "route": "slm_rag",
        "intent": intent_label,
    }

    # Award points
    best_similarity = 0.0
    if kb_results:
        best_similarity = max(
            (item.get("similarity", 0) for item in kb_results), default=0.0
        )

    reward_type = classify_for_reward(route="slm_rag", rag_similarity=best_similarity)
    asyncio.create_task(award_points(user_id, reward_type))

    if reward_type == RewardType.NEW_QUESTION:
        asyncio.create_task(store_new_question(user_id, req.message, best_similarity))

    _safe_log(response_payload)
    return response_payload


async def _handle_openai_rag(req, user_id, target_lang, user_name, history, intent_label):
    """Route 3: OPENAI_RAG — Complex medical, RAG + GPT-4."""
    try:
        final_ans, _kb = await generate_medical_response(
            prompt=req.message,
            target_lang=target_lang,
            history=history,
            user_name=user_name,
        )
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to generate medical response: {e}"
        )

    try:
        save_sakhi_message(user_id, final_ans, target_lang)
    except Exception as e:
        raise HTTPException(
            status_code=500, detail=f"Failed to save Sakhi message: {e}"
        )

    infographic_url, youtube_link = _extract_media_metadata(_kb)

    response_payload = {
        "reply": guardrails.clean_output(final_ans),
        "mode": "medical",
        "language": target_lang,
        "youtube_link": youtube_link,
        "infographic_url": infographic_url,
        "route": "openai_rag",
        "intent": intent_label,
    }

    asyncio.create_task(award_points(user_id, RewardType.MEDICAL))

    _safe_log(response_payload)
    return response_payload


def _extract_media_metadata(kb_results):
    """Extract infographic_url and youtube_link from KB results."""
    infographic_url = None
    youtube_link = None
    if kb_results:
        for item in kb_results:
            if item.get("source_type") == "FAQ":
                if item.get("infographic_url"):
                    infographic_url = item["infographic_url"]
                if item.get("youtube_link"):
                    youtube_link = item["youtube_link"]
                if infographic_url or youtube_link:
                    break
    return infographic_url, youtube_link


def _safe_log(payload: dict):
    """Log response payload safely, handling Unicode errors on Windows."""
    try:
        print(f"Response Payload: {payload}")
    except UnicodeEncodeError:
        print("Response Payload sent (contains special characters)")
