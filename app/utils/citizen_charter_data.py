"""
Citizen Charter data for chatbot: match user questions to relevant charter offices and links.
Used to display the right Citizen Charter based on what the citizen needs in chat.
"""
from typing import List, Dict, Any

# Office slug -> display name and services (aligned with public/routes.py OFFICE_SERVICES)
# Keywords are derived from office name + services for matching user messages.
CITIZEN_CHARTER_OFFICES = {
    'mayor': {
        'name': "Office of the Mayor",
        'services': [
            "Mayor's Clearance", "Marriage Solemnization", "Certificate of Good Moral Character",
            "Certificate of Indigency", "Barangay Clearance Endorsement", "Other Mayor's Office Services"
        ],
        'keywords': ['mayor', "mayor's clearance", 'marriage solemnization', 'good moral character',
                     'indigency', 'barangay clearance', 'clearance', 'moral character'],
    },
    'business_permits': {
        'name': "Business Permits & Licensing Office",
        'services': [
            "New Business Permit", "Business Permit Renewal", "Business Permit Amendment",
            "Business Closure", "Other Business Permit Services"
        ],
        'keywords': ['business permit', 'business license', 'business permits', 'licensing', 'business renewal', 'business closure'],
    },
    'assessor': {
        'name': "Office of the Municipal Assessor",
        'services': [
            "Certificate of No Improvement", "Tax Declaration", "Property Assessment",
            "Transfer of Ownership", "Other Assessor's Office Services"
        ],
        'keywords': ['assessor', 'tax declaration', 'property assessment', 'no improvement', 'transfer of ownership', 'assessment'],
    },
    'treasurer': {
        'name': "Office of the Municipal Treasurer",
        'services': [
            "Real Property Tax Payment", "Business Tax Payment", "Community Tax Certificate",
            "Tax Clearance", "Other Treasurer's Office Services"
        ],
        'keywords': ['treasurer', 'real property tax', 'business tax', 'cedula', 'community tax certificate', 'tax clearance', 'tax payment'],
    },
    'civil_registry': {
        'name': "Office of the Municipal Civil Registrar",
        'services': [
            "Birth Certificate", "Marriage Certificate", "Death Certificate",
            "Certificate of No Marriage (CENOMAR)", "Other Civil Registry Services"
        ],
        'keywords': ['civil registry', 'birth certificate', 'marriage certificate', 'death certificate', 'cenomar', 'no marriage', 'psa', 'certificate'],
    },
    'health': {
        'name': "Municipal Health Office",
        'services': [
            "Health Certificate", "Medical Clearance", "Vaccination",
            "Health Consultation", "Other Health Office Services"
        ],
        'keywords': ['health', 'health certificate', 'medical clearance', 'vaccination', 'health consultation', 'medical'],
    },
    'engineer': {
        'name': "Municipal Engineering Office",
        'services': [
            "Road Construction Permit", "Drainage Permit", "Fence Permit",
            "Engineering Consultation", "Other Engineering Services"
        ],
        'keywords': ['engineer', 'engineering', 'road permit', 'drainage', 'fence permit', 'construction permit'],
    },
    'building_official': {
        'name': "Office of the Building Official",
        'services': [
            "Building Permit", "Occupancy Permit", "Electrical Permit",
            "Plumbing Permit", "Other Building Official Services"
        ],
        'keywords': ['building permit', 'building official', 'occupancy permit', 'electrical permit', 'plumbing permit', 'building'],
    },
    'sangguniang_bayan': {
        'name': "Sangguniang Bayan",
        'services': ["Ordinance Request", "Resolution Request", "Public Hearing", "Other Sangguniang Bayan Services"],
        'keywords': ['sangguniang bayan', 'ordinance', 'resolution', 'sb'],
    },
    'mswdo': {
        'name': "Municipal Social Welfare and Development Office",
        'services': [
            "Social Welfare Assistance", "Senior Citizen ID", "PWD ID",
            "Solo Parent ID", "Other MSWDO Services"
        ],
        'keywords': ['mswdo', 'social welfare', 'senior citizen', 'pwd', 'solo parent', 'senior id', 'pwd id'],
    },
    'agriculturist': {
        'name': "Office of the Municipal Agriculturist",
        'services': ["Agricultural Consultation", "Seed Distribution", "Farming Assistance", "Other Agriculture Services"],
        'keywords': ['agriculture', 'agriculturist', 'farming', 'seed', 'agricultural'],
    },
    'environment': {
        'name': "Municipal Environment and Natural Resources Office",
        'services': ["Environmental Clearance", "Waste Management", "Tree Planting Permit", "Other Environment Services"],
        'keywords': ['environment', 'environmental', 'waste', 'tree permit', 'natural resources'],
    },
    'disaster_risk': {
        'name': "Municipal Disaster Risk Reduction and Management Office",
        'services': ["Disaster Preparedness", "Emergency Response", "Other DRRM Services"],
        'keywords': ['disaster', 'drrm', 'emergency', 'calamity', 'risk reduction'],
    },
    'tourism': {
        'name': "Municipal Tourism Office",
        'services': ["Tourism Information", "Event Permit", "Other Tourism Services"],
        'keywords': ['tourism', 'tourist', 'event permit', 'travel'],
    },
    'waterworks': {
        'name': "Municipal Waterworks Office",
        'services': ["Water Connection", "Water Bill Payment", "Water Service Issue", "Other Waterworks Services"],
        'keywords': ['water', 'waterworks', 'water connection', 'water bill', 'water service'],
    },
    'budget': {
        'name': "Municipal Budget Office",
        'services': ["Budget Information", "Budget Consultation", "Other Budget Office Services"],
        'keywords': ['budget', 'budget office'],
    },
    'accountant': {
        'name': "Municipal Accounting Office",
        'services': ["Accounting Services", "Financial Consultation", "Other Accounting Office Services"],
        'keywords': ['accountant', 'accounting', 'financial'],
    },
    'hrmo': {
        'name': "Human Resource Management Office",
        'services': ["HRMO Services", "Personnel Records", "Other HRMO Services"],
        'keywords': ['hrmo', 'human resource', 'personnel', 'hr'],
    },
    'mpdc': {
        'name': "Municipal Planning and Development Office",
        'services': ["Planning Services", "Development Clearance", "Other MPDC Services"],
        'keywords': ['mpdc', 'planning', 'development', 'municipal planning'],
    },
}

# Base path for citizen charter (no request context needed)
CHARTER_BASE_PATH = "/citizen-charter"


def get_charter_matches(user_message: str, max_matches: int = 3) -> List[Dict[str, Any]]:
    """
    Return list of citizen charter offices that match the user's message.
    Each item: { 'office_slug', 'office_name', 'services', 'charter_url' }.
    """
    if not user_message or not user_message.strip():
        return []
    lower = user_message.strip().lower()
    matches = []
    for slug, data in CITIZEN_CHARTER_OFFICES.items():
        keywords = data.get('keywords', [])
        if any(kw in lower for kw in keywords):
            matches.append({
                'office_slug': slug,
                'office_name': data['name'],
                'services': data['services'],
                'charter_url': f"{CHARTER_BASE_PATH}/{slug}",
            })
            if len(matches) >= max_matches:
                break
    return matches


def is_charter_general_intent(user_message: str) -> bool:
    """True if user is asking for citizen charter in general (e.g. 'citizen charter', 'show charter')."""
    lower = (user_message or '').strip().lower()
    phrases = [
        'citizen charter', 'citizen\'s charter', 'show charter', 'view charter',
        'what is the citizen charter', 'where is the citizen charter', 'charter for',
        'list of offices charter', 'all charters', 'municipal charter',
    ]
    return any(p in lower for p in phrases)


def get_all_charter_links() -> List[Dict[str, Any]]:
    """Return all offices with charter links (for 'show me citizen charter' intent)."""
    return [
        {
            'office_slug': slug,
            'office_name': data['name'],
            'charter_url': f"{CHARTER_BASE_PATH}/{slug}",
        }
        for slug, data in CITIZEN_CHARTER_OFFICES.items()
    ]
