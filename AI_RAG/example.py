def make_loud(func):
    def wrapper():
        text=func()
        return text.upper()
    return wrapper



@make_loud
def greet():
    return "hello"

print(greet())