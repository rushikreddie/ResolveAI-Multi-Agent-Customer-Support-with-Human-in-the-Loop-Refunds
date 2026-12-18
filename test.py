from app.services.llm import respond

output = respond("You are a helpful assistant.", "What is the capital of France?")
print(output)  # Expected output: "The capital of France is Paris."
# from app.config import settings
# region_name=settings.aws_region
# print(f"AWS Region: {region_name}")