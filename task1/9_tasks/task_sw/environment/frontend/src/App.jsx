import React, { useState } from 'react'

function App() {
  const [ingredients, setIngredients] = useState('')
  const [recipe, setRecipe] = useState('')
  const [loading, setLoading] = useState(false)

  const handleGenerate = async () => {
    // Bug: Out-of-order responses from concurrent requests will overwrite the state with stale data.
    setLoading(true)
    
    try {
      const response = await fetch(`http://localhost:8000/generate?ingredients=${encodeURIComponent(ingredients)}`, {
        method: 'POST'
      });
      const data = await response.json()
      setRecipe(data.recipe)
    } catch (err) {
      console.error(err)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div>
      <h1>AI Recipe Generator</h1>
      <input 
        type="text" 
        value={ingredients} 
        onChange={e => setIngredients(e.target.value)} 
        placeholder="Enter ingredients..."
      />
      <button onClick={handleGenerate}>
        {loading ? 'Generating...' : 'Generate Recipe'}
      </button>
      
      {recipe && (
        <div id="recipe-container">
          <h2>Your Recipe:</h2>
          <p>{recipe}</p>
        </div>
      )}
    </div>
  )
}

export default App
