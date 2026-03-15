package es.udc.bjjapp.backend.model.services;

import es.udc.bjjapp.backend.model.entities.User;
import es.udc.bjjapp.backend.model.exceptions.InstanceNotFoundException;

public interface PermissionChecker {

	User checkUser(Long userId) throws InstanceNotFoundException;

}
