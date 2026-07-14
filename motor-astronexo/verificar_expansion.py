import sys
from expansion_marketing import extraer_leads_gmaps

def test_extraccion():
    print("Iniciando prueba automatizada de extraccion B2B via Google Maps (Selenium)...")
    leads = extraer_leads_gmaps("pizzeria", "Madrid", 2)
    
    if not leads:
        print("ERROR: No se extrajo ningun lead.")
        sys.exit(1)
        
    print(f"EXITO: Se extrajeron {len(leads)} leads.")
    
    for i, lead in enumerate(leads):
        print(f"\nLead {i+1}:")
        print(f" - Nombre: {lead.get('nombre')}")
        print(f" - Telefono: {lead.get('telefono')}")
        print(f" - Web: {lead.get('web')}")
        print(f" - ID: {lead.get('id')}")
        
        # Validaciones basicas
        assert lead.get("nombre"), "El lead no tiene nombre."
        assert lead.get("id").startswith("gmaps/"), "El ID no tiene el prefijo gmaps/."
        
    print("\nTodo funciona correctamente. Prueba completada (Exit code 0).")
    sys.exit(0)

if __name__ == "__main__":
    test_extraccion()
