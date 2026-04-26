# ai-service/test_subcategorize.py
from services.gemini_vision_service import _subcategorize_technique

def test_engine():
    print("🚀 Iniciando Test de Subcategorización Técnica...")

    # Caso 1: Kimura desde Side Control (Brazo doblado)
    res1 = _subcategorize_technique(
        "joint_lock", 
        {"left_elbow_angle": 85, "right_elbow_angle": 90}, 
        {"position_base": "side_control"}
    )
    assert res1 == "Kimura", f"Fallo Caso 1: {res1}"
    print("✅ Caso 1: joint_lock + side_control (flexión) -> Kimura")

    # Caso 2: Armbar (Brazo estirado)
    res2 = _subcategorize_technique(
        "joint_lock", 
        {"left_elbow_angle": 175, "right_elbow_angle": 90}, 
        {"position_base": "mount"}
    )
    assert res2 == "Armbar", f"Fallo Caso 2: {res2}"
    print("✅ Caso 2: joint_lock + elbow=175° -> Armbar")

    # Caso 3: Rear Naked Choke
    res3 = _subcategorize_technique("choke", None, {"position_base": "back"})
    assert res3 == "Rear Naked Choke", f"Fallo Caso 3: {res3}"
    print("✅ Caso 3: choke + back -> Rear Naked Choke")

    # Caso 4: Failsafe (Sin datos)
    res4 = _subcategorize_technique("sweep", None, None)
    assert res4 == "Sweep", f"Fallo Caso 4: {res4}"
    print("✅ Caso 4: Manejo de None/Failsafe correcto")

    # Caso 5: 50/50 nunca puede resolverse como Armbar
    res5 = _subcategorize_technique(
        "joint_lock",
        {"left_elbow_angle": 175, "right_elbow_angle": 90},
        {"position_base": "5050_guard"}
    )
    assert res5 == "Leg Lock", f"Fallo Caso 5: {res5}"
    print("✅ Caso 5: joint_lock + 5050_guard -> Leg Lock")

    print("\n🏆 ¡Todos los tests de la Fase 2 han pasado con éxito!")

if __name__ == "__main__":
    test_engine()
