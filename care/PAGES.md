# Pages that the user asked to have checked

How to open them, without a browser and without an approval (since 28 December 2026):

    python3 -m collector.look ask "https://page one" "https://page two" ...

At most 30 addresses in one command, and only pages of websites that are already in the app or in this list. So the own page of a new offer is opened before the offer is added. It takes 2 to 5 minutes (give it 10) and prints what opened and the folder. For each page: `pageN.json` has all its words (`text`), its links (`links`: address, words) and its pictures; `pageN.jpg` shows it. Read the words first, and the picture when the words are not clear. The words of a product page can also name other products and "from SAR ..." messages: take the price of the item itself, and look at the picture when in doubt. A page in another currency, or empty, is `unread`.

"The page is not there any more" for a product: the product is gone. "Refused", "not allowed by the site" or "did not open": leave it, do not try another way.

## These open

- https://imcoffers.com/
- https://dammam.saudigermanhealth.com/en/offers
- https://riyadh.saudigermanhealth.com/en/offers
- https://jeddah.saudigermanhealth.com/en/offers
- https://madinah.saudigermanhealth.com/en/offers
- https://makkah.saudigermanhealth.com/en/offers
- https://aseer.saudigermanhealth.com/en/offers
- https://hail.saudigermanhealth.com/en/offers
- https://n-c.sa/
- https://mazayaclinics.net/en/offers-en/
- https://ymp.com.sa/ar/offers
- https://sag4spa.com/packages
- https://sag4spa.com/offers
- https://www.papajohns.sa/offers
- https://chiffon-ksa.com/branches/rayan.html
- https://alwafahyper.com/offers
- https://www.ggjeddah.com/
- https://www.yammak.com/riyadh-maid-service
- https://www.yammak.com/jeddah-maid-service
- https://www.yammak.com/riyadh-ac-service-repair
- https://www.yammak.com/riyadh-professional-sofa-cleaning
- https://lumirental.com/en/offers
- https://www.theebonline.com/offers-theeb/

## These refuse GitHub

The user's rule of 28 December 2026: what needs no permission is done by itself in every run. What needs the user's permission waits until the user writes "check now" in the chat of that run. So leave these pages in the run itself, and say at the end how many offers wait. After "check now", open them with WebFetch, which asks the user: first the lists whose offers were seen longest ago, then the own pages of offers that changed or are new, and offers of these sites that somebody reported (`python3 -m collector.check todo 40 every` also lists single offers). Compare them with their care file, save as always, and say what was checked and what is left. If the user does not approve, stop. Never open them in another way. Single offers of Motory open through GitHub, its list does not.

- https://refine.sa/
- https://www.flyadeal.com/flights/en-sa/
- https://ksa.motory.com/en/cars-offers/
- https://www.cobone.com/en/deals/rest-ksa/all
- https://www.cobone.com/en/deals/rest-ksa/all?page=2
- https://www.cobone.com/en/deals/makkah-ksa-other-cities
- https://www.cobone.com/en/deals/taif-ksa-other-cities
- https://www.cobone.com/en/deals/al-ahsa-ksa-other-cities
- https://www.cobone.com/en/deals/jubail-ksa-other-cities
- https://www.cobone.com/en/deals/yanbu-ksa-other-cities
- https://www.cobone.com/en/deals/beauty-spa-riyadh
- https://www.cobone.com/en/deals/beauty-spa-jeddah
- https://www.cobone.com/en/deals/beauty-spa-dammam
- https://www.cobone.com/en/deals/food-dining-riyadh
- https://www.cobone.com/en/deals/food-dining-jeddah
- https://www.cobone.com/en/deals/food-dining-dammam
- https://www.cobone.com/en/deals/activities-riyadh
- https://www.cobone.com/en/deals/activities-jeddah
- https://www.cobone.com/en/deals/activities-dammam
- https://www.cobone.com/en/deals/auto-riyadh
- https://www.cobone.com/en/deals/auto-jeddah
- https://www.cobone.com/en/deals/auto-dammam
- https://www.cobone.com/en/deals/wellness-riyadh/filter/wellness/fitness-gyms
- https://www.cobone.com/en/deals/jeddah
- https://www.cobone.com/en/deals/wellness-dammam
- https://www.cobone.com/en/deals/global/travels-sa
- https://www.cobone.com/en/deals/jewellery-riyadh
- https://mobily.com.sa/web/en/personal/home/fiber-prepaid/fiber-prepaid-500
- https://mobily.com.sa/web/en/personal/home/fiber-prepaid/fiber-prepaid-1gb
- https://mobily.com.sa/wps/portal/web/personal/home-services/mobily-air-fiber/details/5g%20air%20fiber%20200mb/5g%20air%20fiber%20200mb
- https://www.stc.com.sa/en/personal/campaign/national-day-offers.html
