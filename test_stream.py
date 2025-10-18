# Quick test to verify streaming delay visibility
import time

sentence = "Thank you, Manish. Could you please tell me a bit more about yourself and your background?"
words = sentence.split()

print("Starting word-by-word stream with 150ms delay:")
for i, word in enumerate(words):
    word_chunk = word if i == 0 else ' ' + word
    print(f"Chunk {i+1}: '{word_chunk}'", flush=True)
    time.sleep(0.15)

print("\nStream complete!")
