import os
import sys
import json
import logging
from datetime import datetime
from typing import Optional

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..', '..'))

from app.services.audio_service import audio_service

logger = logging.getLogger(__name__)


def generate_audio_overview(
    source_document: str,
    target_length: str = "medium",
    target_audience: str = "general",
    audio_style: str = "conversational",
    tts_service: Optional[str] = None,
    db_session: Optional[object] = None,
    notebook_id: Optional[int] = None,
    document_id: Optional[int] = None,
) -> dict:
    """
    Generate Audio Overview from text documents using TTS synthesis.

    Args:
        source_document: Path to source document or document identifier
        target_length: Target audio length (short: 1-2min, medium: 3-5min, long: 5-10min)
        target_audience: Target audience (technical, general, executive)
        audio_style: Audio style (formal, conversational, podcast)
        tts_service: TTS service to use
        db_session: Database session (required for backend audio service)
        notebook_id: Notebook ID (required when using backend audio service)
        document_id: Document ID (required when using backend audio service)

    Returns:
        Dictionary with paths to script, TTS text, SSML, metadata, and audio
    """
    if not source_document:
        raise ValueError("source_document is required")

    if notebook_id and document_id and db_session:
        result = audio_service.generate_audio_summary(
            db=db_session,
            notebook_id=notebook_id,
            document_id=document_id,
            voice=tts_service,
        )
        if result:
            return {
                "script": result.get("text_summary", ""),
                "tts_text": result.get("text_summary", ""),
                "ssml": "",
                "metadata": json.dumps({
                    "source_document": source_document,
                    "audio_length_seconds": result.get("duration", "0:00"),
                    "target_audience": target_audience,
                    "audio_style": audio_style,
                    "generated_date": result.get("created_at", datetime.now().isoformat()),
                    "tts_service": tts_service or "default",
                }, indent=2, ensure_ascii=False),
                "audio": result.get("audio_path", ""),
            }
        else:
            raise RuntimeError("Audio summary generation failed")

    text_content = _read_source_document(source_document)
    if not text_content:
        raise ValueError(f"Could not read source document: {source_document}")

    script = _generate_script(text_content, source_document, target_length, target_audience, audio_style)
    tts_text = _convert_to_tts_format(script)
    ssml = _convert_to_ssml(script, tts_service)

    metadata = {
        "source_document": os.path.basename(source_document),
        "audio_length_seconds": _estimate_duration(tts_text),
        "word_count": len(tts_text.split()),
        "target_audience": target_audience,
        "audio_style": audio_style,
        "key_topics": _extract_key_topics(text_content),
        "generated_date": datetime.now().isoformat(),
        "tts_service": tts_service or "none",
    }

    base_path = os.path.splitext(source_document)[0]

    script_path = f"{base_path}_script.md"
    with open(script_path, "w", encoding="utf-8") as f:
        f.write(script)

    tts_path = f"{base_path}_tts.txt"
    with open(tts_path, "w", encoding="utf-8") as f:
        f.write(tts_text)

    ssml_path = f"{base_path}_tts.ssml"
    with open(ssml_path, "w", encoding="utf-8") as f:
        f.write(ssml)

    metadata_path = f"{base_path}_metadata.json"
    with open(metadata_path, "w", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, ensure_ascii=False)

    return {
        "script": script_path,
        "tts_text": tts_path,
        "ssml": ssml_path,
        "metadata": metadata_path,
        "audio": "",
    }


def _read_source_document(file_path: str) -> str:
    if not os.path.exists(file_path):
        return ""
    ext = os.path.splitext(file_path)[1].lower()
    try:
        if ext == ".md":
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                return f.read()
        elif ext == ".pdf":
            try:
                import pypdf
                reader = pypdf.PdfReader(file_path)
                return "\n".join(page.extract_text() or "" for page in reader.pages)
            except ImportError:
                logger.warning("pypdf not available, cannot read PDF")
                return ""
        elif ext in (".docx", ".doc"):
            try:
                import docx
                doc = docx.Document(file_path)
                return "\n".join(p.text for p in doc.paragraphs)
            except ImportError:
                logger.warning("python-docx not available, cannot read Word docs")
                return ""
    except Exception as e:
        logger.error(f"Failed to read document {file_path}: {e}")
        return ""
    return ""


def _generate_script(text: str, doc_name: str, length: str, audience: str, style: str) -> str:
    lines = text.strip().split("\n")
    title = lines[0].strip("# ").strip() if lines else os.path.basename(doc_name)
    paragraphs = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]

    word_limits = {"short": 200, "medium": 500, "long": 1000}
    max_words = word_limits.get(length, 500)

    key_points = paragraphs[:5]

    style_intro = {
        "formal": f"Welcome to the Audio Overview of {title}. This document was prepared for {audience} audience.",
        "conversational": f"Hi, welcome to the Audio Overview of {title}. Over the next few minutes, I'll walk you through the key points.",
        "podcast": f"Hey there! You're listening to the Audio Overview of {title}. Let's dive into what this is all about.",
    }

    intro = style_intro.get(style, style_intro["conversational"])

    main_content = "\n\n".join(f"Key Point {i+1}: {p}" for i, p in enumerate(key_points) if len(p.split()) <= max_words)

    conclusion = f"To summarize, this covers {title}. For full details, refer to the complete document. Thank you for listening."

    return f"# Audio Overview Script\n\n## Introduction\n{intro}\n\n## Main Content\n{main_content}\n\n## Conclusion\n{conclusion}"


def _convert_to_tts_format(script: str) -> str:
    lines = script.split("\n")
    tts_lines = []
    for line in lines:
        line = line.strip()
        if line.startswith("#") or line.startswith("##"):
            continue
        if line:
            tts_lines.append(line)
    return " [pause] ".join(tts_lines)


def _convert_to_ssml(script: str, voice: Optional[str] = None) -> str:
    tts_text = _convert_to_tts_format(script)
    voice_attr = f' name="{voice}"' if voice else ""
    return f"""<speak>
  <prosody rate="medium"{voice_attr}>
    {tts_text.replace('[pause]', '<break time="500ms"/>')}
  </prosody>
</speak>"""


def _estimate_duration(text: str, chars_per_second: float = 8.0) -> str:
    if not text:
        return "0:00"
    total_seconds = int(len(text) / chars_per_second)
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    return f"{minutes}:{seconds:02d}"


def _extract_key_topics(text: str) -> list[str]:
    lines = [l.strip() for l in text.split("\n") if l.strip().startswith("#") and l.strip() != "#"]
    return [l.strip("# ").strip() for l in lines[:5]]


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Generate audio overview from document")
    parser.add_argument("source_document", help="Path to source document")
    parser.add_argument("--target-length", default="medium", choices=["short", "medium", "long"])
    parser.add_argument("--target-audience", default="general", choices=["technical", "general", "executive"])
    parser.add_argument("--audio-style", default="conversational", choices=["formal", "conversational", "podcast"])
    parser.add_argument("--tts-service", help="TTS service to use")
    args = parser.parse_args()

    result = generate_audio_overview(
        source_document=args.source_document,
        target_length=args.target_length,
        target_audience=args.target_audience,
        audio_style=args.audio_style,
        tts_service=args.tts_service,
    )
    print(json.dumps(result, indent=2, ensure_ascii=False))
