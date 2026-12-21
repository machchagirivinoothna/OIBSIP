
import string
import secrets
import pyperclip


def generate_password():

    print("\n================================")
    print("   RANDOM PASSWORD GENERATOR")
    print("================================")

    # Step 1: Password length validation
    while True:
        try:
            length = int(input("Enter password length (minimum 8): "))

            if length < 8:
                print("Password length must be at least 8.")
            else:
                break

        except ValueError:
            print("Invalid input! Enter numbers only.")

    # Step 2: Character selection
    print("\nChoose character types:")
    print("1. Uppercase letters")
    print("2. Lowercase letters")
    print("3. Numbers")
    print("4. Special symbols")

    while True:
        choices = input("Enter your choices (example: 1234): ")
        choices = "".join(dict.fromkeys(choices))

        if not choices:
            print("Please select at least one option.")

        elif any(choice not in "1234" for choice in choices):
            print("Invalid choice! Select only 1, 2, 3 or 4.")

        else:
            break

    # Step 3: Exclude confusing characters
    print("\nExclude confusing characters?")
    print("1. Yes")
    print("2. No")

    while True:
        exclude = input("Enter your choice: ")

        if exclude in ["1", "2"]:
            break
        else:
            print("Please enter 1 or 2.")

    # Step 4: Build character sets
    character_sets = []

    if "1" in choices:
        character_sets.append(string.ascii_uppercase)

    if "2" in choices:
        character_sets.append(string.ascii_lowercase)

    if "3" in choices:
        character_sets.append(string.digits)

    if "4" in choices:
        character_sets.append(string.punctuation)

    if exclude == "1":
        confusing = "O0Il1"

        character_sets = [
            "".join(c for c in group if c not in confusing)
            for group in character_sets
        ]

    if len(character_sets) > length:
        print("Password length is too small for selections.")
        return

    # Step 5: Generate password
    characters = "".join(character_sets)

    password = [
        secrets.choice(group)
        for group in character_sets
    ]

    for i in range(length - len(password)):
        password.append(secrets.choice(characters))

    secrets.SystemRandom().shuffle(password)

    final_password = "".join(password)

    # Step 6: Password strength
    score = 0

    if len(final_password) >= 12:
        score += 1

    if any(c.isupper() for c in final_password):
        score += 1

    if any(c.islower() for c in final_password):
        score += 1

    if any(c.isdigit() for c in final_password):
        score += 1

    if any(c in string.punctuation for c in final_password):
        score += 1

    print("\n================================")
    print("Generated Password:", final_password)
    print("Password Length:", len(final_password))

    if score <= 2:
        print("Password Strength: Weak")
    elif score <= 4:
        print("Password Strength: Medium")
    else:
        print("Password Strength: Strong")

    print("================================")

    # Step 7: User menu
    while True:
        print("\n1. Copy Password")
        print("2. Generate Another Password")
        print("3. Exit")

        option = input("Choose an option: ")

        if option == "1":
            pyperclip.copy(final_password)
            print("Password copied successfully!")

        elif option == "2":
            return

        elif option == "3":
            print("Thank you for using Password Generator!")
            raise SystemExit

        else:
            print("Invalid option! Please choose 1, 2 or 3.")


# Main program
while True:
    generate_password()
