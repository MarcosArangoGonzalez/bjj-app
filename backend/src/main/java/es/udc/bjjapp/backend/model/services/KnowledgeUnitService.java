package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.KnowledgeUnit;
import es.udc.bjjapp.backend.model.entities.Publication;

import java.util.List;

public interface KnowledgeUnitService {

    List<KnowledgeUnit> regenerateForPublication(Publication publication);
}
