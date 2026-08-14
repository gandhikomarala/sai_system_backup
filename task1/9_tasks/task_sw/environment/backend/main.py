import time

from fastapi import Depends, FastAPI
from sqlalchemy import Column, Integer, String, create_engine
from sqlalchemy.orm import Session, declarative_base, sessionmaker

app = FastAPI()

engine = create_engine("sqlite:////app/recipes.db", connect_args={"check_same_thread": False})
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()

class Recipe(Base):
    __tablename__ = "recipes"
    id = Column(Integer, primary_key=True, index=True)
    ingredients = Column(String, index=True)
    generated_text = Column(String)

Base.metadata.create_all(bind=engine)

# Bug: Singleton session shared across concurrent requests (Not thread-safe!)
class DatabaseSessionManager:
    def __init__(self):
        self.db = SessionLocal()
        
    def __call__(self):
        return self.db

get_db = DatabaseSessionManager()

def mock_ai_generate(ingredients: str):
    time.sleep(0.5) # simulate network latency
    return f"Recipe for {ingredients}: Mix well and cook on low heat for 20 mins."

@app.post("/generate")
def generate_recipe(ingredients: str, db: Session = Depends(get_db)):
    # AI generation
    generated = mock_ai_generate(ingredients)
    
    new_recipe = Recipe(ingredients=ingredients, generated_text=generated)
    db.add(new_recipe)
    
    # Sleep to force thread pool overlap and crash the shared session
    time.sleep(0.1)
    
    db.commit()
    db.refresh(new_recipe)
    
    return {"id": new_recipe.id, "recipe": generated}
