"""Teaching fixture: compute the mean of a line of whitespace-separated scores."""
import sys

scores = [float(item) for item in sys.stdin.read().split()]
print("Mean:", sum(scores) / len(scores))
