"""
Agent service — LangChain Agent with Gemini 2.0 Flash for BJJ biomechanical feedback.

Phase 5B: Neuro-symbolic agent architecture.

Architecture:
- LLM: Gemini 2.0 Flash (temperature=0.3, max_iterations=4)
- Tools:
  1. search_bjj_theory: RAG retrieval from ChromaDB
  2. check_angle_safety: Joint angle safety analysis (injury risk detection)
- Output: 2-4 sentence biomechanical feedback paragraph

Critical: Agent failure NEVER crashes pipeline. Returns None on error.
"""

import logging
from typing import Dict, Optional

from langchain_google_genai import ChatGoogleGenerativeAI
from langchain.agents import AgentExecutor, create_tool_calling_agent, tool
from langchain.prompts import ChatPromptTemplate
from config import Settings
from services.rag_service import RagService

logger = logging.getLogger(__name__)


class AgentService:
    """
    LangChain Agent for BJJ biomechanical feedback generation.

    Provides:
    - analyze_frame(): Generate feedback for a single frame using RAG + tools

    Resilience:
    - LLM failure → return None (NEVER raises exception)
    - Tool failure → agent continues with partial information
    - Maximum iterations: 4 (prevents infinite loops)
    """

    def __init__(self, rag_service: RagService, settings: Settings):
        """
        Initialize LangChain Agent with Gemini 2.0 Flash.

        Args:
            rag_service: RagService for knowledge retrieval
            settings: Application settings
        """
        self.rag = rag_service
        self.settings = settings
        self.logger = logging.getLogger(__name__)

        if not settings.agent_enabled:
            self.logger.info("AGENT_ENABLED=false — LLM agent disabled; heuristic feedback remains available")
            self.llm = None
            self._executor = None
            return

        # Initialize Gemini 2.0 Flash
        self.logger.info(
            "Initializing %s agent (temperature=%.2f, max_iterations=%d)",
            settings.gemini_model,
            settings.agent_temperature,
            settings.agent_max_iterations
        )
        self.llm = ChatGoogleGenerativeAI(
            model=settings.gemini_model,
            temperature=settings.agent_temperature,
            google_api_key=settings.gemini_api_key
        )

        self._executor = None  # Lazy initialization

    def _build_executor(self) -> AgentExecutor:
        """
        Build LangChain Agent with tools (lazy initialization).

        Tools:
        1. search_bjj_theory: Query ChromaDB for technique knowledge
        2. check_angle_safety: Analyze joint angles for injury risk

        Prompt:
        - System: You are a BJJ biomechanics expert
        - Workflow: 1) Check safety, 2) Search theory, 3) Generate paragraph
        - Format: Single paragraph, no bullets/headers, specific and actionable
        """
        rag_ref = self.rag  # Capture for closure

        @tool
        def search_bjj_theory(technique: str) -> str:
            """
            Search BJJ knowledge base for technique theory.

            Args:
                technique: BJJ technique name (e.g., "armbar", "guard", "mount")

            Returns:
                Concatenated relevant knowledge chunks or "No specific knowledge found."
            """
            chunks = rag_ref.retrieve(technique, category=technique)
            if chunks:
                return "\n---\n".join(chunks)
            return "No specific knowledge found."

        @tool
        def check_angle_safety(
            left_elbow: float | None,
            right_elbow: float | None,
            left_knee: float | None,
            right_knee: float | None
        ) -> str:
            """
            Analyze joint angles for injury risk.

            Safety thresholds:
            - Elbow hyperextension: >170° (risk of ligament damage)
            - Knee compression: <20° (risk of meniscus/ACL stress)

            Args:
                left_elbow: Left elbow angle (degrees)
                right_elbow: Right elbow angle (degrees)
                left_knee: Left knee angle (degrees)
                right_knee: Right knee angle (degrees)

            Returns:
                Comma-separated list of safety alerts or "No safety concerns."
            """
            alerts = []

            if left_elbow and left_elbow > 170:
                alerts.append(f"LEFT elbow hyperextension: {left_elbow:.1f}° (risk >170°)")
            if right_elbow and right_elbow > 170:
                alerts.append(f"RIGHT elbow hyperextension: {right_elbow:.1f}° (risk >170°)")

            if left_knee and left_knee < 20:
                alerts.append(f"LEFT knee compression: {left_knee:.1f}° (risk <20°)")
            if right_knee and right_knee < 20:
                alerts.append(f"RIGHT knee compression: {right_knee:.1f}° (risk <20°)")

            return ", ".join(alerts) if alerts else "No safety concerns."

        tools = [search_bjj_theory, check_angle_safety]

        # Agent prompt: Biomechanics expert with structured workflow
        prompt = ChatPromptTemplate.from_messages([
            ("system", """You are a BJJ biomechanics expert analyzing technique execution.

Workflow:
1. Use check_angle_safety to detect injury risks in joint angles
2. Use search_bjj_theory to retrieve technique knowledge from the BJJ manual
3. Generate a 2-4 sentence paragraph with specific, actionable feedback

Output format:
- Single paragraph (NO bullets, NO headers, NO numbered lists)
- Specific and actionable (mention exact angles if relevant)
- Focus on BOTH safety AND technique quality
- Professional but encouraging tone

Example good output:
"Your armbar shows good hip positioning with the spine at 15.2°, maintaining control. However, the left elbow is hyperextended at 172.5° which risks ligament damage - focus on keeping the elbow bent at submission entry. The right knee angle of 145° indicates proper leg positioning for leverage. Consider tightening your legs around the opponent's shoulder to increase control before extending the arm."

Example bad output:
"- Good hip positioning
- Left elbow hyperextension issue
- Right knee looks good"
"""),
            ("human", "{input}"),
            ("placeholder", "{agent_scratchpad}")
        ])

        agent = create_tool_calling_agent(self.llm, tools, prompt)

        return AgentExecutor(
            agent=agent,
            tools=tools,
            verbose=False,  # Set to True for debugging
            max_iterations=self.settings.agent_max_iterations,
            handle_parsing_errors=True  # Gracefully handle LLM output parsing errors
        )

    def analyze_frame(
        self,
        detected_class: str,
        joint_angles: Dict[str, float | None],
        confidence: float,
        player_role: str = "NEUTRAL",
    ) -> str | None:
        """
        Generate biomechanical feedback for a single frame.

        Args:
            detected_class: Technique name (e.g., "armbar", "technique_unknown")
            joint_angles: Dictionary of 6 joint angles (from JointAngles.model_dump())
            confidence: YOLO detection confidence (0.0-1.0)

        Returns:
            Biomechanical feedback paragraph (2-4 sentences), or None on failure

        Resilience:
        - HTTP timeout → return None
        - LLM API error → return None
        - Agent max iterations exceeded → return None
        - NEVER raises exception (critical for pipeline resilience)

        Example:
            feedback = agent.analyze_frame(
                detected_class="armbar",
                joint_angles={
                    "left_elbow_angle": 172.5,
                    "right_elbow_angle": 155.0,
                    "left_knee_angle": 145.0,
                    "right_knee_angle": 140.0,
                    "hip_spine_angle": 15.2,
                    "spine_tilt_angle": 10.5
                },
                confidence=0.87
            )
        """
        try:
            # Lazy initialization of executor
            if self._executor is None:
                self._executor = self._build_executor()
                self.logger.info("AgentExecutor initialized")

            # Build input for agent
            input_text = f"""Technique: {detected_class} (confidence: {confidence:.2f})
Player role: {player_role}

Joint Angles:
- Left Elbow:  {joint_angles.get('left_elbow_angle')}°
- Right Elbow: {joint_angles.get('right_elbow_angle')}°
- Left Knee:   {joint_angles.get('left_knee_angle')}°
- Right Knee:  {joint_angles.get('right_knee_angle')}°
- Hip-Spine:   {joint_angles.get('hip_spine_angle')}°
- Spine Tilt:  {joint_angles.get('spine_tilt_angle')}°

Generate a 2-4 sentence biomechanical feedback paragraph."""

            # Invoke agent
            self.logger.debug(
                "Invoking agent for technique='%s' (confidence=%.2f)",
                detected_class, confidence
            )
            result = self._executor.invoke({"input": input_text})

            feedback = result.get("output")
            if feedback:
                self.logger.info(
                    "Agent generated feedback for '%s' (%d chars)",
                    detected_class, len(feedback)
                )
                return feedback
            else:
                self.logger.warning("Agent returned empty output for '%s'", detected_class)
                return None

        except Exception as exc:
            # CRITICAL: Don't crash pipeline, log error and return None
            self.logger.error(
                "Agent failed for technique='%s': %s",
                detected_class, exc
            )
            return None  # Pipeline continues with feedback=None

    # ── Heuristic fallback (no LLM required) ─────────────────────────────────

    _POSITION_LABELS = {
        "mount":        "posición de monta",
        "mount1":       "posición de monta",
        "mount2":       "posición de monta alta",
        "side_control": "control lateral",
        "back":         "control de espalda",
        "closed_guard": "guardia cerrada",
        "open_guard":   "guardia abierta",
        "half_guard":   "media guardia",
        "5050_guard":   "guardia 50/50",
        "standing":     "posición de pie",
        "takedown":     "derribo en curso",
        # Phase 5D: Roboflow technique classes
        "sweep":        "barrido",
        "guard_pass":   "pasada de guardia",
        "joint_lock":   "llave articular",
        "choke":        "estrangulación",
    }

    def _build_angle_alerts(self, joint_angles: Dict[str, float | None]) -> list[str]:
        """Return human-readable observations for notable joint angles."""
        notes = []
        le = joint_angles.get("left_elbow_angle")
        re = joint_angles.get("right_elbow_angle")
        lk = joint_angles.get("left_knee_angle")
        rk = joint_angles.get("right_knee_angle")

        if le and le > 165:
            notes.append(f"codo izquierdo muy extendido ({le:.0f}°)")
        if re and re > 165:
            notes.append(f"codo derecho muy extendido ({re:.0f}°)")
        if lk and lk < 30:
            notes.append(f"rodilla izquierda muy comprimida ({lk:.0f}°)")
        if rk and rk < 30:
            notes.append(f"rodilla derecha muy comprimida ({rk:.0f}°)")
        if lk and lk > 150:
            notes.append(f"pierna izquierda extendida ({lk:.0f}°)")
        if rk and rk > 150:
            notes.append(f"pierna derecha extendida ({rk:.0f}°)")
        return notes

    def generate_heuristic_feedback(
        self,
        rf_position: Optional[str],
        joint_angles: Dict[str, float | None],
        dominant_athlete: Optional[str],
    ) -> str:
        """
        Generate position-based biomechanical feedback without calling the LLM.

        Used when:
        - Agent is disabled (AGENT_ENABLED=false)
        - detected_class is technique_unknown after fusion

        Args:
            rf_position: RF-predicted position label (e.g. "mount1", "closed_guard")
            joint_angles: Dict of 6 joint angles (may contain None for occluded joints)
            dominant_athlete: "top" | "bottom" | "standing" | "neutral"

        Returns:
            2-3 sentence feedback string. Never raises.
        """
        try:
            angle_alerts = self._build_angle_alerts(joint_angles)

            # TODO(human): implement the position-to-feedback mapping below.
            # Given rf_position (e.g. "mount1", "closed_guard", "side_control"),
            # dominant_athlete ("top"/"bottom"/"standing"/"neutral"), and angle_alerts
            # (list of notable angle observations already built above),
            # return a 2-3 sentence string in Spanish that:
            #   1. Names the detected position using _POSITION_LABELS (or a generic
            #      "situación de grappling" if the position is unknown/None).
            #   2. Mentions 1-2 angle_alerts if any exist, or confirms balanced geometry.
            #   3. Gives a brief positional suggestion (e.g., weight distribution for
            #      mount, hip escape for guard bottom, arm position for side control).
            # See _POSITION_LABELS dict above for the Spanish label mappings.

            # --- Temporary minimal implementation (replace with yours above) ---
            pos_label = self._POSITION_LABELS.get(rf_position or "", "situación de grappling")
            sentence1 = f"El sistema ha detectado una {pos_label}."

            if angle_alerts:
                sentence2 = f"Observaciones biomecánicas: {', '.join(angle_alerts[:2])}."
            else:
                sentence2 = "La geometría articular se encuentra dentro de rangos normales."

            suggestions = {
                "top":     "Mantén el peso bajo y los codos pegados al cuerpo para conservar el control.",
                "bottom":  "Utiliza el puente de cadera y los frames de brazo para crear espacio y recuperar guardia.",
                "standing": "Mantén las rodillas flexionadas y el centro de gravedad bajo para mejorar el equilibrio.",
            }
            sentence3 = suggestions.get(dominant_athlete or "", "Continúa con la secuencia técnica manteniendo buena postura.")
            return f"{sentence1} {sentence2} {sentence3}"

        except Exception as exc:
            self.logger.error("generate_heuristic_feedback failed: %s", exc)
            return (
                "El sistema detectó actividad de grappling con YOLO. "
                "Análisis técnico no disponible en este momento."
            )

    def infer_technique_tags(
        self,
        rf_position: Optional[str],
        technique_signal: Optional[str],
        technique_confidence: float,
        joint_angles: Dict[str, float | None],
        rf_confidence: float = 0.0,
        player_role: str = "NEUTRAL",
    ) -> Dict:
        """
        Cross-validate Roboflow technique against RF position and role compatibility.

        Args:
            rf_position:          RF-predicted position label (e.g. "mount1", "closed_guard2")
            technique_signal:     Roboflow technique class (e.g. "joint_lock") or None
            technique_confidence: Roboflow confidence (0.0–1.0)
            joint_angles:         Dict of 6 joint angles (may contain None for occluded joints)
            rf_confidence:        RF position confidence (0.0–1.0), used in score formula
            player_role:          Geometric role from detect_player_role() as fallback

        Returns:
            Dict with keys:
                - primary_class:        str   — fused technique or position label
                - primary_confidence:   float — score_final when full, position conf otherwise
                - suggested_tags:       list  — up to 3 {tag, confidence} dicts
                - technique_discarded:  bool  — True if Roboflow signal was impossible
                - inference_mode:       str   — "full" | "position_only"
                - player_role:          str   — role used for validation
        """
        from constants.bjj_logic import (
            validate_inference, get_role,
            TECHNIQUE_TAGS, POSITION_FALLBACK_TAGS, get_position_base,
        )

        pos_base = get_position_base(rf_position or "")
        # Derive role from RF position label (ViCoS suffix); fall back to geometric role
        role = get_role(rf_position) if rf_position else player_role
        technique_discarded = False
        inference_mode = "position_only"
        tags = []

        if technique_signal and validate_inference(rf_position or "", technique_signal, role):
            # Compatible — compute weighted confidence score
            rf_conf_safe = rf_confidence or 0.0   # guard against None
            score_final = round((rf_conf_safe * 0.4) + (technique_confidence * 0.6), 3)
            inference_mode = "full"

            specifics = TECHNIQUE_TAGS.get((pos_base, technique_signal), [])
            for i, name in enumerate(specifics[:3]):
                conf = round(score_final * max(0.3, 1.0 - i * 0.25), 3)
                tags.append({"tag": name, "confidence": conf})
            primary_class = technique_signal
            primary_confidence = score_final

        elif technique_signal:
            # Physically impossible combination — discard Roboflow, fall back to position.
            # No suggested_tags: position tag will be derived by Java from primaryDetectedClass.
            technique_discarded = True
            self.logger.info(
                "Technique '%s' incompatible with position '%s' (role=%s) — discarded",
                technique_signal, pos_base, role,
            )
            primary_class = rf_position or "technique_unknown"
            primary_confidence = 0.3

        else:
            # No technique signal — position-only mode.
            # No suggested_tags: position tag will be derived by Java from primaryDetectedClass.
            primary_class = rf_position or "technique_unknown"
            primary_confidence = 0.25

        return {
            "primary_class": primary_class,
            "primary_confidence": primary_confidence,
            "suggested_tags": tags,
            "technique_discarded": technique_discarded,
            "inference_mode": inference_mode,
            "player_role": role,
        }
