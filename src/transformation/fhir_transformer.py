"""
FHIR Transformation Module

This module transforms patient data into FHIR R4 format resources.
Specifically creates Patient, Encounter, and Condition resources.
"""

import logging
from typing import Dict, Any, List
from datetime import datetime
import json
from fhir.resources.patient import Patient
from fhir.resources.humanname import HumanName
from fhir.resources.contactpoint import ContactPoint
from fhir.resources.encounter import Encounter
from fhir.resources.condition import Condition
from fhir.resources.reference import Reference
from fhir.resources.codeableconcept import CodeableConcept
from fhir.resources.coding import Coding
from fhir.resources.period import Period

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class FHIRTransformer:
    """Transform patient data into FHIR R4 resources."""

    def __init__(self):
        """Initialize the FHIR transformer."""
        self.system_uri = "http://example.org/fhir"

    def transform_patient(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform patient data into FHIR Patient resource.

        Args:
            patient_data: Dictionary containing patient information

        Returns:
            FHIR Patient resource as dictionary
        """
        try:
            # Create HumanName
            name = HumanName(
                family=patient_data.get('last_name'),
                given=[patient_data.get('first_name')],
                use="official"
            )

            # Create contact points
            contact_points = []
            if patient_data.get('phone'):
                contact_points.append(ContactPoint(
                    system="phone",
                    value=patient_data.get('phone'),
                    use="home"
                ))
            if patient_data.get('email'):
                contact_points.append(ContactPoint(
                    system="email",
                    value=patient_data.get('email')
                ))

            # Create Patient resource
            patient = Patient(
                id=patient_data.get('patient_id'),
                name=[name],
                gender=patient_data.get('gender', 'unknown'),
                birthDate=patient_data.get('date_of_birth'),
                telecom=contact_points if contact_points else None
            )

            return json.loads(patient.json())

        except Exception as e:
            logger.error(f"Error transforming patient data: {e}")
            raise

    def transform_encounter(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform encounter data into FHIR Encounter resource.

        Args:
            patient_data: Dictionary containing encounter information

        Returns:
            FHIR Encounter resource as dictionary
        """
        try:
            encounter_id = f"{patient_data.get('patient_id')}-{patient_data.get('encounter_date')}"

            # Create patient reference
            patient_ref = Reference(
                reference=f"Patient/{patient_data.get('patient_id')}"
            )

            # Create encounter class (LIST of CodeableConcept)
            # Note: In fhir.resources v7, Encounter.class_fhir expects a LIST
            encounter_class = [CodeableConcept(
                coding=[Coding(
                    system="http://terminology.hl7.org/CodeSystem/v3-ActCode",
                    code="AMB",
                    display="ambulatory"
                )]
            )]

            # Create period
            # Note: In fhir.resources v7, it's called 'actualPeriod' not 'period'
            encounter_date = patient_data.get('encounter_date')
            actual_period = None
            if encounter_date:
                actual_period = Period(start=encounter_date)

            # Create Encounter resource
            encounter = Encounter(
                id=encounter_id,
                status="finished",
                subject=patient_ref,
                class_fhir=encounter_class,  # LIST of CodeableConcept
                actualPeriod=actual_period   # Called 'actualPeriod' in v7
            )

            return json.loads(encounter.json())

        except Exception as e:
            logger.error(f"Error transforming encounter data: {e}")
            raise

    def transform_condition(self, patient_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Transform diagnosis data into FHIR Condition resource.

        Args:
            patient_data: Dictionary containing diagnosis information

        Returns:
            FHIR Condition resource as dictionary
        """
        try:
            condition_id = f"{patient_data.get('patient_id')}-{patient_data.get('diagnosis_code')}"

            # Create patient reference
            patient_ref = Reference(
                reference=f"Patient/{patient_data.get('patient_id')}"
            )

            # Create encounter reference
            encounter_ref = Reference(
                reference=f"Encounter/{patient_data.get('patient_id')}-{patient_data.get('encounter_date')}"
            )

            # Create diagnosis coding
            diagnosis_code = patient_data.get('diagnosis_code')
            diagnosis_desc = patient_data.get('diagnosis_description', '')

            code = CodeableConcept(
                coding=[Coding(
                    system="http://hl7.org/fhir/sid/icd-10",
                    code=diagnosis_code,
                    display=diagnosis_desc
                )],
                text=diagnosis_desc
            )

            # Create clinical status (REQUIRED in FHIR R4)
            # This indicates whether the condition is active, resolved, etc.
            clinical_status = CodeableConcept(
                coding=[Coding(
                    system="http://terminology.hl7.org/CodeSystem/condition-clinical",
                    code="active",
                    display="Active"
                )],
                text="Active"
            )

            # Create Condition resource
            condition = Condition(
                id=condition_id,
                subject=patient_ref,
                encounter=encounter_ref,
                code=code,
                clinicalStatus=clinical_status,  # Required field
                recordedDate=patient_data.get('encounter_date')
            )

            return json.loads(condition.json())

        except Exception as e:
            logger.error(f"Error transforming condition data: {e}")
            raise

    def transform_row(self, row_data: Dict[str, Any]) -> Dict[str, List[Dict[str, Any]]]:
        """
        Transform a complete row of data into FHIR resources.

        Args:
            row_data: Dictionary containing patient, encounter, and condition data

        Returns:
            Dictionary containing lists of FHIR resources by type
        """
        try:
            patient = self.transform_patient(row_data)
            encounter = self.transform_encounter(row_data)
            condition = self.transform_condition(row_data)

            return {
                'patient': patient,
                'encounter': encounter,
                'condition': condition,
                'patient_id': row_data.get('patient_id'),
                'source_data': row_data
            }

        except Exception as e:
            logger.error(f"Error transforming row: {e}")
            raise

    def transform_batch(self, data_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Transform multiple rows of data into FHIR resources.

        Args:
            data_rows: List of dictionaries containing patient data

        Returns:
            List of transformed FHIR resource bundles
        """
        transformed_data = []

        for idx, row in enumerate(data_rows):
            try:
                transformed = self.transform_row(row)
                transformed_data.append(transformed)
            except Exception as e:
                logger.error(f"Error transforming row {idx}: {e}")
                continue

        logger.info(f"Successfully transformed {len(transformed_data)} of {len(data_rows)} rows")
        return transformed_data


def main():
    """Example usage of the FHIRTransformer class."""
    sample_data = {
        'patient_id': 'P001',
        'first_name': 'John',
        'last_name': 'Doe',
        'date_of_birth': '1980-05-15',
        'gender': 'male',
        'phone': '555-0101',
        'email': 'john.doe@email.com',
        'diagnosis_code': 'E11.9',
        'diagnosis_description': 'Type 2 diabetes mellitus without complications',
        'encounter_date': '2024-01-15',
        'practitioner_name': 'Dr. Smith'
    }

    transformer = FHIRTransformer()
    result = transformer.transform_row(sample_data)

    print("Patient Resource:")
    print(json.dumps(result['patient'], indent=2))
    print("\nEncounter Resource:")
    print(json.dumps(result['encounter'], indent=2))
    print("\nCondition Resource:")
    print(json.dumps(result['condition'], indent=2))


if __name__ == "__main__":
    main()
