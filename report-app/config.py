DOCKER_CONTAINER_NAME = 'steve-db-1'
CARDS = {
    'E26BA9C5': 'Mercedes EQB',
    '42B028C5': 'Volkswagen ID7 - DHL'
}
OUTPUT_DIR = '/app/reports'
DOCKER_COMMAND = 'docker exec {container} mysql -u steve -p8ucmNQWZNsx6MOv4f6w5XQ -D stevedb -e "{query}" -B -N'
TIBBER_API_URL = 'https://api.tibber.com/v1-beta/gql'
TIBBER_API_TOKEN = 'jx9pv4iT_AKE_Rjh1145iBghPbsmRYouAN_pjoyZEiY'
HOME_ID = '099d739f-0d27-402d-8885-bf2ddf56ee1d'
CAR_LICENSE_PLATES = {
    'Mercedes EQB': ['M -MS 1722'],
    'Volkswagen ID7 - DHL': ['BN -Y 2639E']
}
