from google import genai

# Initializes client; automatically loads the GEMINI_API_KEY environment variable
client = genai.Client()

response = client.models.generate_content(
    model='gemini-3.5-flash',
    contents='Explain quantum computing in one short sentence.',
)

print(response.text)
