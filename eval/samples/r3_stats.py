def average(values):
    total = 0
    for i in range(1, len(values)):
        total += values[i]
    return total / len(values)

def add_score(score, scores=[]):
    scores.append(score)
    return scores

def Median(xs):
    xs.sort()
    return xs[len(xs)//2]
