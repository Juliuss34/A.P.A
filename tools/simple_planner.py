#!/usr/bin/env python3
"""
Simple Planner - Planification à court terme (jours/semaines)
Gère la séquençage de tâches avec dépendances et échéanciers.
"""

import json
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Dict, Any, Optional
from collections import defaultdict

class SimplePlanner:
    """Planificateur simple pour la planification à court terme."""
    
    def __init__(self, plan_file: str = "C:\\A.P.A\\plans\\current_plan.json"):
        self.plan_file = Path(plan_file)
        self.plan_file.parent.mkdir(parents=True, exist_ok=True)
        self.tasks = []
        
    def add_task(self, name: str, due_date: datetime, dependencies: List[str] = None, 
                priority: int = 5) -> str:
        """Ajoute une tâche au plan."""
        task = {
            "id": len(self.tasks) + 1,
            "name": name,
            "due_date": due_date.isoformat(),
            "dependencies": dependencies or [],
            "priority": priority,
            "status": "pending"
        }
        
        self.tasks.append(task)
        self._save_plan()
        return task["id"]
    
    def get_next_task(self) -> Optional[Dict]:
        """Récupère la prochaine tâche exécutable."""
        pending = [t for t in self.tasks if t["status"] == "pending"]
        if not pending:
            return None
        
        # Trier par priorité puis par date d'échéance
        pending.sort(key=lambda x: (x["priority"], datetime.fromisoformat(x["due_date"])))
        
        next_task = pending[0]
        next_task["status"] = "scheduled"
        self._save_plan()
        return next_task
    
    def _save_plan(self):
        """Sauvegarde le plan dans un fichier JSON."""
        with open(self.plan_file, 'w', encoding='utf-8') as f:
            json.dump({
                "created_at": datetime.utcnow().isoformat() + "Z",
                "tasks": self.tasks
            }, f, indent=2)

# Usage exemple
if __name__ == "__main__":
    planner = SimplePlanner()
    
    # Ajouter des tâches
    task1_id = planner.add_task("Vérifier sécurité système", 
                                datetime.now() + timedelta(hours=2),
                                priority=5)
    task2_id = planner.add_task("Mettre à jour les paquets",
                                datetime.now() + timedelta(hours=4),
                                dependencies=[task1_id],
                                priority=4)
    task3_id = planner.add_task("Générer rapport d'audit",
                                datetime.now() + timedelta(days=1),
                                dependencies=[task2_id],
                                priority=3)
    
    print(f"Tâches ajoutées : {len(planner.tasks)}")
    print(f"Prochaine tâche : {planner.get_next_task()['name']}")
