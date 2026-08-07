import sys
sys.path.append("C:\\Users\\Alejo\\workspace\\projects\\RAG-finances\\agents")
from response_validator import ResponseValidationAgent

# Test user query
user_query = "What is the difference between Kotlin and Java?"

# Sample assistant response
response = "Kotlin is a modern, statically-typed language that runs on the JVM. It's designed to be more concise and safer than Java. Kotlin has features like null safety, coroutines, and seamless interoperability with Java."

# Initialize the validator
validator = ResponseValidationAgent(llm_client=None)  # Pass a valid llm_client

# Validate
is_valid, reason = validator.validate_response(user_query, response)

# Output
print(f"Validation Result: {is_valid}")
print(f"Reason: {reason}")