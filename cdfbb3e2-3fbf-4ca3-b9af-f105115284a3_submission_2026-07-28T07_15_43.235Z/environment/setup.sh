#!/bin/bash
set -e

mkdir -p /app/data /app/output

python3 << 'PYEOF'
import csv
import random
import math
import os

random.seed(2026)

categories = ["spam", "promo", "social"]

spam_templates = [
    "WINNER Claim your free prize now by clicking this link",
    "URGENT Your account has been compromised verify immediately",
    "Congratulations you have won a lottery claim your reward today",
    "Exclusive offer buy one get one free limited time only",
    "Make money fast work from home earn thousands per day",
    "Free enhancement pills best prices online",
    "Click here to claim your inheritance from a foreign prince",
    "Cheap luxury watches designer bags discounted prices",
    "Nigerian prince needs your help transfer millions",
    "Hot singles in your area want to meet you tonight",
    "Lose weight fast with this miracle pill no exercise needed",
    "You have been selected for a special gift card reward",
]

promo_templates = [
    "Your order has been shipped and will arrive by Friday",
    "New season collection now available at exclusive prices",
    "Thank you for your purchase enjoy your new product",
    "Flash sale ending soon up to 50 percent off all items",
    "Your weekly deal check out these top picks for you",
    "Member exclusive early access to the new collection",
    "We miss you come back and save 20 percent today",
    "Seasonal clearance all end of season items reduced",
    "Your wishlist items are now on sale limited stock",
    "Free shipping on all orders over 50 dollars this week",
    "Anniversary sale celebrate with us get 30 percent off",
    "Restock alert your favorite item is back in stock",
]

social_templates = [
    "Hey great seeing your photo from the weekend party",
    "Can you believe we won the championship last night",
    "Dinner plans this Saturday are you coming",
    "Check out this funny video my friend sent me yesterday",
    "Happy birthday to the best person I know",
    "Anyone want to join us for hiking this weekend",
    "The movie was amazing highly recommend you watch it",
    "Miss you all wish we could hang out soon",
    "Just moved to a new city let me know if you are around",
    "Throwback photo from our trip to the mountains",
    "Anyone playing online tonight want to team up",
    "The concert last night was absolutely incredible",
]

rows = []
for i in range(200):
    cat = random.choice(categories)
    if cat == "spam":
        template = random.choice(spam_templates)
    elif cat == "promo":
        template = random.choice(promo_templates)
    else:
        template = random.choice(social_templates)
    
    label = cat
    if random.random() < 0.08:
        label = random.choice([" spam ", "PROMO", "Social ", " social", " SPAM", " promo ", " SOCIAL"])
    label = label.strip()
    
    if random.random() < 0.15:
        template = template.replace("free", "free, no payment required")
    if random.random() < 0.10:
        template = template.replace("claim", '"claim"')
    if random.random() < 0.08:
        template = template.replace("click", "click\there")
    if random.random() < 0.05:
        template = template.replace("today", "today\nvisit our site")
    
    if random.random() < 0.03:
        label = ""
    
    sender = "sender{idx}@example.com".format(idx=i + 1)
    if random.random() < 0.1:
        sender = " sender{idx}@example.com ".format(idx=i + 1)
    
    subject = "Re: {t}".format(t=template[:50]) if random.random() < 0.5 else template[:50]
    
    rows.append({
        "sender": sender,
        "subject": subject,
        "body": template,
        "category": label,
    })

os.makedirs("/app/data", exist_ok=True)
with open("/app/data/dataset.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=["sender", "subject", "body", "category"], quoting=csv.QUOTE_MINIMAL)
    writer.writeheader()
    for row in rows:
        writer.writerow(row)

print("Dataset generated")
PYEOF
echo "Setup complete"
